"""Fetch only the CPU speech assets. Never called by the translation server."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import urllib.request
import speech_packs

DEST = Path(__file__).resolve().parent / "voice" / "vieneu"

def prepare_runtime():
    if os.name != "nt" or (DEST.parent / "msvcp140_1.dll").exists():
        return
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        vs = Path(os.environ.get(variable, "")) / "Microsoft Visual Studio"
        candidates = sorted(vs.glob("*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT/msvcp140_1.dll"))
        if candidates:
            DEST.parent.mkdir(exist_ok=True)
            shutil.copy2(candidates[-1], DEST.parent)
            break


def download(repo, revision, files, folder):
    metadata = f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true"
    with urllib.request.urlopen(metadata, timeout=45) as response:
        entries = {item["rfilename"]: item for item in json.load(response)["siblings"]}
    for name in files:
        info = entries[name]
        dest = folder / Path(name).name
        dest.parent.mkdir(exist_ok=True, parents=True)
        def valid(path):
            if not path.is_file() or path.stat().st_size != info["size"]:
                return False
            with path.open("rb") as data:
                if "lfs" in info:
                    return hashlib.file_digest(data, "sha256").hexdigest() == info["lfs"]["sha256"]
                header = f"blob {info['size']}\0".encode()
                return hashlib.sha1(header + data.read()).hexdigest() == info["blobId"]
        if valid(dest):
            continue
        part = dest.with_name(dest.name + ".part")
        url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}"
        print(f"{name} ({info['size']:,} bytes)", flush=True)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=90) as response, part.open("wb") as out:
                    shutil.copyfileobj(response, out, 1024 * 1024)
                if not valid(part):
                    raise OSError(f"Incomplete or corrupt file: {name}")
                part.replace(dest)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2)


def main():
    prepare_runtime()
    speech_packs.prepare()
    backbone = "pnnbao-ump/VieNeu-TTS-v3-Turbo"
    revision = "b5daee790bf7f94da74232259b4d8388dd2b80a7"
    graphs = ("vieneu_prefill.onnx", "vieneu_decode_step.onnx", "vieneu_acoustic_cached.onnx",
              "vieneu_backbone_shared.data", "vieneu_v3_heads.npz", "config.json", "tokenizer.json")
    download(backbone, revision, ["LICENSE", "NOTICE"], DEST)
    download(backbone, revision, ["onnx_update/" + name for name in graphs], DEST / "onnx")
    codec = "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX"
    version = "ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae"
    cache = DEST / "hub" / ("models--" + codec.replace("/", "--"))
    download(codec, version, ["moss_audio_tokenizer_decode_full.onnx",
              "moss_audio_tokenizer_decode_shared.data", "moss_audio_tokenizer_decode_step.onnx",
              "codec_browser_onnx_meta.json", "moss_audio_tokenizer_encode.onnx",
              "moss_audio_tokenizer_encode.data", "README.md"], cache / "snapshots" / version)
    (cache / "refs").mkdir(exist_ok=True)
    (cache / "refs/main").write_text(version, encoding="ascii")


if __name__ == "__main__":
    main()
