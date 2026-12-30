"""Pinned offline speech packs from sherpa-onnx's tts-models release."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Pack:
    lang: str
    gender: str
    directory: str
    package: str
    digest: str
    sid: int = 0

    @property
    def model(self):
        if self.package.startswith("vits-piper-"):
            return self.package.removeprefix("vits-piper-") + ".onnx"
        return "model.onnx"

    def ready(self, root):
        folder = root / self.directory
        extra = ("lexicon.txt",) if self.lang == "zh" else ("espeak-ng-data/phontab", "espeak-ng-data/phondata")
        return all((folder / name).is_file() for name in (self.model, "tokens.txt", *extra))


# First installed voice per language is the default. Keep existing directories.
PACKS = {
    "Lessac": Pack("en", "female", "en", "vits-piper-en_US-lessac-medium",
                   "9e3febfacf0abf4270172d2958bcec246032b7e88efc2720840cc80c93de334e"),
    "Ryan": Pack("en", "male", "en-ryan", "vits-piper-en_US-ryan-medium",
                 "c546af78b6395b4e7c4ce1ed899438b64426a362f5d4ec5fecd090ded9ad7505"),
    "MeloTTS": Pack("zh", "female", "zh", "vits-melo-tts-zh_en",
                    "826530766943389dad1512371db97997f51676922039268178105d79b5db8217"),
    "Chaowen": Pack("zh", "male", "zh-chaowen", "vits-piper-zh_CN-chaowen-medium",
                    "1b69bdcf10bb6331c7f8a7591940febeb175c6bb86caa3802d96531f8e4ad211"),
    "DaveFX": Pack("es", "male", "es", "vits-piper-es_ES-davefx-medium",
                   "a3f6beb54a9cb893279f72978a22f807a4d9fc9c7848157b524d5cc7b7f58b22"),
    "SHARVARD": Pack("es", "female", "es-sharvard", "vits-piper-es_ES-sharvard-medium",
                     "b30a7a83df0518f0ee1c7039506648cade99f1f9b498fc49ed2ced2e2536bb5a", sid=1),
    "SIWIS": Pack("fr", "female", "fr", "vits-piper-fr_FR-siwis-medium",
                  "375909aa30842b3a4efa10b1beb1d761af792960ae6873b4d53889f96c66195b"),
    "Tom": Pack("fr", "male", "fr-tom", "vits-piper-fr_FR-tom-medium",
                "3d8258ef8466b5d5f2cc46c06e1415d3d01c9cbaeed8b6d5b3d152073672472c"),
}



def prepare():
    # Only setup and build invoke this function. Inference never downloads assets.
    import hashlib
    from importlib.metadata import distribution
    import shutil
    import tarfile
    import tempfile
    import urllib.request

    root = Path(__file__).resolve().parent
    cache = root / "build"
    dest = root / "voice" / "vits"
    cache.mkdir(exist_ok=True)
    dest.mkdir(parents=True, exist_ok=True)
    sherpa = distribution("sherpa-onnx")
    license_file = next(f for f in sherpa.files if f.as_posix().endswith(".dist-info/licenses/LICENSE"))
    shutil.copyfile(license_file.locate(), dest / "Sherpa-ONNX-LICENSE.txt")
    base = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
    for pack in PACKS.values():
        folder = dest / pack.directory
        package = pack.package
        if pack.ready(dest):
            continue
        archive = cache / (package + ".tar.bz2")
        print(f"Preparing {package}", flush=True)
        if not archive.is_file():
            with urllib.request.urlopen(base + archive.name, timeout=90) as response, \
                    archive.with_suffix(".part").open("wb") as out:
                shutil.copyfileobj(response, out, 1024 * 1024)
            archive.with_suffix(".part").replace(archive)
        with archive.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != pack.digest:
                raise ValueError(f"Invalid download: {archive}")
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            with tarfile.open(archive, "r:bz2") as tar:
                tar.extractall(tmp, filter="data")
            extracted = Path(tmp) / pack.directory
            (Path(tmp) / package).rename(extracted)
            if not pack.ready(Path(tmp)):
                raise ValueError(f"Incomplete voice pack: {package}")
            shutil.copytree(extracted, folder, dirs_exist_ok=True)
            (folder / "SOURCE.txt").write_text(base + archive.name + "\n", encoding="utf-8")


if __name__ == "__main__":
    prepare()
