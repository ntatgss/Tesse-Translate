"""Build the portable Windows app with multilingual translation, ASR and TTS."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import wave

import engine
import build_voice
import prepare_tts
import speech_packs

ROOT = Path(__file__).resolve().parent
NAME = "TesseTranslate"

def check_voice(url):
    with urllib.request.urlopen(url + "/api/status", timeout=10) as response:
        status = json.load(response)
    if set(status["voice"]) != set(engine.DEFAULT_LANGUAGES) or not status["voiceAuto"]:
        raise RuntimeError("Missing speech recognition models")
    if set(status["tts"]["languages"]) != set(engine.DEFAULT_LANGUAGES):
        raise RuntimeError("Missing speech synthesis models")
    for lang, text in [
        ("vi", "Xin chào, rất vui được gặp bạn."),
        ("en", "Hello, how are you today?"),
        ("zh", "你好，很高兴认识你。"),
        ("es", "Buenos días, muchas gracias por tu ayuda."),
        ("fr", "Bonjour, merci beaucoup pour votre aide."),
    ]:
        choices = status["tts"]["choices"][lang]
        if {v["gender"] for v in choices} != {"male", "female"}:
            raise RuntimeError(f"Missing voice for {lang}")
        names = [v["name"] for v in choices] if lang != "vi" else [status["tts"]["default"]]
        for voice in names:
            data = json.dumps({"text": text, "lang": lang, "voice": voice}).encode()
            with urllib.request.urlopen(url + "/api/tts", data, timeout=120) as response:
                with wave.open(io.BytesIO(response.read())) as wav:
                    if (wav.getparams()[:2] != (1, 2) or wav.getframerate() < 16000
                            or not any(wav.readframes(wav.getnframes()))):
                        raise RuntimeError(f"Invalid TTS audio for {voice}")
            print(f"TTS OK ({lang}, {voice})")
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(bytes(32000))
    for mode in (*engine.DEFAULT_LANGUAGES, "auto"):
        with urllib.request.urlopen(url + "/api/voice?lang=" + mode, audio.getvalue(), timeout=90) as response:
            result = json.load(response)
        if result["text"] or (mode != "auto" and result["source"] != mode):
            raise RuntimeError(f"Unexpected ASR response for silence: {result!r}")
    print("TinyASR OK (vi, en, zh, es, fr, auto)")


def check_app(folder):
    # Run outside the source tree and require the bundled models and web assets.
    env = os.environ.copy()
    env.pop("TESSE_MODELS", None)
    with subprocess.Popen(
        [folder / f"{NAME}.exe", "--no-browser", "--port", "0"],
        cwd=folder, env=env, stdout=subprocess.PIPE, encoding="utf-8",
    ) as process:
        try:
            url = process.stdout.readline().strip().removeprefix("Tesse Translate: ")
            if not url.startswith("http://127.0.0.1:"):
                raise RuntimeError("Local server failed to start")
            check_voice(url)
            for path in ("/", "/app.js", "/style.css"):
                with urllib.request.urlopen(url + path, timeout=10) as response:
                    if not response.read():
                        raise RuntimeError(f"Missing asset {path}")
            for text, source, target in [
                ("I would like to book a room for two people.", "en", "vi"),
                ("Xin chào! Rất vui được gặp bạn.", "vi", "en"),
                ("Buenos días, muchas gracias.", "es", "en"),
                ("Bonjour, merci beaucoup pour votre aide.", "fr", "vi"),
                ("我喜欢学习中文。", "zh", "vi"),
            ]:
                data = json.dumps(dict(text=text, source="auto", target=target)).encode()
                request = urllib.request.Request(url + "/api/translate", data,
                                                 {"Content-Type": "application/json"})
                with urllib.request.urlopen(request, timeout=60) as response:
                    result = json.load(response)
                if (result["source"] != source or not result["text"].strip()
                        or result["text"] == text or "▁" in result["text"] or len(result["text"]) > 200):
                    raise RuntimeError(f"Translation failed: {result!r}")
                print(f'{source} -> {target}: {result["text"]}')
        finally:
            process.terminate()


def main():
    os.chdir(ROOT)
    build_voice.main()
    prepare_tts.prepare_runtime()
    if not list(prepare_tts.DEST.glob("hub/*/refs/main")):
        prepare_tts.main()
    else:
        speech_packs.prepare()
    subprocess.run([sys.executable, "app.py", "--prepare", "vi", "zh", "fr", "es"], check=True)
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as staging:
        folder = stage(Path(staging))
        destination = ROOT / "dist" / NAME
        # Preserve any extra language packs installed after a previous build.
        shutil.copytree(folder, destination, dirs_exist_ok=True)
        shutil.make_archive(str(destination) + "-win-x64", "zip", staging, NAME)
        print(destination / f"{NAME}.exe")


def stage(staging):
    build = ROOT / "build"
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--name", NAME, "--onedir",
        "--specpath", str(build), "--distpath", staging, "--noupx",
        "--add-data", f"{ROOT / 'web'}:web", "--collect-data", "langdetect",
        "--collect-binaries", "ctranslate2", "--collect-binaries", "onnxruntime",
        "--collect-binaries", "sherpa_onnx",
        "--collect-data", "sea_g2p", "--collect-data", "sacremoses",
        "--add-data", f"{Path(sys.prefix) / 'Lib/site-packages/vieneu/assets/voices_v3_turbo.json'}:vieneu/assets",
        "--hidden-import", "huggingface_hub.file_download",
        "--exclude-module", "librosa", "--exclude-module", "gradio",
        "--exclude-module", "scipy", "--exclude-module", "sklearn",
        "--exclude-module", "pandas", "--exclude-module", "numba", "app.py",
    ], check=True)
    folder = Path(staging) / NAME
    shutil.copytree(ROOT / "voice", folder / "voice")
    pairs = [pair for lang in engine.DEFAULT_LANGUAGES if lang != "en"
             for pair in (f"en-{lang}", f"{lang}-en")]
    for pair in pairs:
        shutil.copytree(engine.MODELS / pair, folder / "models" / pair)
    check_app(folder)
    return folder


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
