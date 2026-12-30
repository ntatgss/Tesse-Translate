"""Local speech synthesis. Models are loaded on first playback."""
from functools import lru_cache
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import sys
import threading
import wave

from engine import ROOT
import speech_packs

DATA = ROOT / "voice" / "vieneu"
VITS = ROOT / "voice" / "vits"
DEFAULT = "Mai Anh"
LOCK = threading.Lock()


def vietnamese_voices():
    spec = find_spec("vieneu")
    if not spec or not (DATA / "onnx/vieneu_backbone_shared.data").is_file():
        return []
    try:
        asset = Path(spec.origin).parent / "assets/voices_v3_turbo.json"
        presets = json.loads(asset.read_text(encoding="utf-8"))["presets"]
        voices = [{"name": name, "region": info["region"], "gender": info["gender"]}
                  for name, info in presets.items()]
        return voices
    except (OSError, ValueError, KeyError):
        return []


@lru_cache(maxsize=1)
def settings():
    voices = vietnamese_voices()
    languages = {"vi": DEFAULT} if voices else {}
    choices = {"vi": voices} if voices else {}
    if find_spec("sherpa_onnx"):
        for name, pack in speech_packs.PACKS.items():
            if pack.ready(VITS):
                languages.setdefault(pack.lang, name)
                choices.setdefault(pack.lang, []).append({"name": name, "gender": pack.gender})
    return {"voices": voices, "default": DEFAULT, "languages": languages, "choices": choices}


@lru_cache(maxsize=1)
def load_model():
    # The SDK resolves the codec via the Hub cache even with an explicit ONNX path.
    os.environ.update(HF_HUB_CACHE=str(DATA / "hub"), HF_HUB_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_PROGRESS_BARS="1")
    if sys.platform == "win32":
        with os.add_dll_directory(str(DATA.parent)):
            import onnxruntime
    from vieneu.v3turbo import V3TurboVieNeuTTS
    return V3TurboVieNeuTTS(backbone_repo=str(DATA), onnx_dir=str(DATA / "onnx"),
                            device="cpu", backend="onnx", precision="fp32", threads=6)


@lru_cache(maxsize=4)
def load_vits(voice):
    import sherpa_onnx as sherpa

    pack = speech_packs.PACKS[voice]
    folder = VITS / pack.directory
    chinese = pack.lang == "zh"
    vits = sherpa.OfflineTtsVitsModelConfig(
        model=str(folder / pack.model),
        tokens=str(folder / "tokens.txt"),
        lexicon=str(folder / "lexicon.txt") if chinese else "",
        data_dir="" if chinese else str(folder / "espeak-ng-data"),
    )
    rules = [folder / name for name in ("date.fst", "number.fst", "new_heteronym.fst")] if chinese else []
    config = sherpa.OfflineTtsConfig(
        model=sherpa.OfflineTtsModelConfig(vits=vits, num_threads=4, provider="cpu"),
        rule_fsts=",".join(str(path) for path in rules if path.is_file()),
    )
    if not config.validate():
        raise ValueError("Cấu hình giọng đọc offline không hợp lệ.")
    return sherpa.OfflineTts(config)


def balance_speech(samples, rate):
    """Match active speech near -19 dBFS, preserving pauses and soft-limiting peaks."""
    import numpy as np

    if not samples.size:
        return samples
    block = max(1, rate // 25)
    # Ignore quiet 40 ms frames so pauses don't increase the gain.
    energy = np.add.reduceat(samples * samples, np.arange(0, samples.size, block)) / block
    active = energy[energy > max(1e-8, energy.max() * 0.001)]
    if not active.size:
        return samples
    gain = min(10.0, 10 ** (-19 / 20) / np.sqrt(active.mean()))
    result = samples * gain
    peaks = np.abs(result) > 0.8
    x = result[peaks]
    result[peaks] = np.sign(x) * (0.8 + 0.16 * np.tanh((np.abs(x) - 0.8) / 0.16))
    return result


def synthesize(text, voice=None, lang="vi"):
    if not isinstance(text, str) or not text.strip() or len(text) > 256:
        raise ValueError("Mỗi đoạn đọc cần từ 1 đến 256 ký tự.")
    config = settings()
    if not isinstance(lang, str) or lang not in config["languages"]:
        raise ValueError("Chưa có giọng đọc offline cho ngôn ngữ này.")
    default = config["languages"][lang]
    if voice is None:
        voice = default
    available = [v["name"] for v in config["choices"][lang]]
    if not isinstance(voice, str) or voice not in available:
        raise ValueError("Giọng đọc không hợp lệ.")
    with LOCK:
        if lang == "vi":
            model = load_model()
            samples = model.infer(text.strip(), voice=voice)
            rate = model.sample_rate
        else:
            import numpy as np
            audio = load_vits(voice).generate(text.strip(), sid=speech_packs.PACKS[voice].sid)
            rate = audio.sample_rate
            samples = balance_speech(np.asarray(audio.samples, dtype=np.float32), rate)
        if not samples.size:
            raise ValueError("Không có âm thanh cho đoạn này.")
        pcm = (samples.clip(-1, 1) * 32767).astype("<i2").tobytes()
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as out:
            out.setparams((1, 2, rate, 0, "NONE", ""))
            out.writeframes(pcm)
        return buffer.getvalue()
