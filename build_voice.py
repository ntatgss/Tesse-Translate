"""Compile the bundled multilingual offline Windows recognizer."""
import gzip
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
SOURCE = BUILD / "tinyasr"
REVISION = "c2e03f26442ab2e4b9e14c3919a85eede2f86d84"
PACKS = ("vi.tzf", "en-ru-uk.tzf", "zh.tzf", "en-es-it-pt.tzf", "fr-de.tzf",
         "tinylid.bin", "silero_vad.onnx")


def main():
    BUILD.mkdir(exist_ok=True)
    if not (SOURCE / "Cargo.toml").exists() or any(
            not (SOURCE / "models" / (pack + ".gz")).exists() for pack in PACKS):
        if not (SOURCE / ".git").exists():
            subprocess.run(["git", "clone", "--filter=blob:none", "--no-checkout",
                            "https://github.com/dkaraush/tinyasr.git", SOURCE], check=True)
        # Fetch just the library and the models needed by the app.
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "/Cargo.toml",
                        "/src/", "/LICENSE", *[f"/models/{p}.gz" for p in PACKS]],
                       cwd=SOURCE, check=True)
        subprocess.run(["git", "checkout", "--detach", REVISION], cwd=SOURCE, check=True)
    data = BUILD / "voice-data"
    data.mkdir(exist_ok=True)
    for name in PACKS:
        compressed = SOURCE / "models" / (name + ".gz")
        target = data / name
        if not target.exists() or target.stat().st_mtime < compressed.stat().st_mtime:
            with gzip.open(compressed) as src, target.with_suffix(".tmp").open("wb") as dest:
                shutil.copyfileobj(src, dest)
            target.with_suffix(".tmp").replace(target)
    subprocess.run(["cargo", "build", "--release", "--offline", "--locked",
                    "--manifest-path", "native/Cargo.toml", "--target-dir", "build/voice-target"],
                   cwd=ROOT, check=True)
    out = ROOT / "voice"
    out.mkdir(exist_ok=True)
    shutil.copy2(BUILD / "voice-target/release/tesse-voice.exe", out)
    shutil.copy2(SOURCE / "LICENSE", out / "TinyASR-LICENSE.txt")
    shutil.copy2(ROOT / "native/Silero-LICENSE.txt", out)
    (out / "NOTICE.txt").write_text(
        f"TinyASR and models, https://github.com/dkaraush/tinyasr/tree/{REVISION}\n"
        "Silero VAD, https://github.com/snakers4/silero-vad\n", encoding="utf-8")


if __name__ == "__main__":
    main()
