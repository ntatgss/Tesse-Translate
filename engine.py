"""Local translation engine. No network access during inference."""
import json, os, re, sys, threading, urllib.request, zipfile, tempfile, shutil, importlib.util
from pathlib import Path
from urllib.parse import urlparse
from collections import deque
from functools import lru_cache
import io
import urllib.error
import subprocess
import wave

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
MODELS = Path(os.getenv("TESSE_MODELS", str(ROOT / "models"))).resolve()
LANGS = {"vi":"Tiếng Việt","en":"English","zh":"中文","ja":"日本語","ko":"한국어","fr":"Français","de":"Deutsch","es":"Español","th":"ไทย","id":"Bahasa Indonesia","ar":"العربية","ru":"Русский","pt":"Português","hi":"हिन्दी"}
INDEX = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
LOCK = threading.RLock()
DEFAULT_LANGUAGES = ("vi", "en", "zh", "es", "fr")
TOKENIZERS = ("sentencepiece.model", "bpe.model")

def model_files_present(folder):
    return (folder / "model/model.bin").is_file() and any((folder / n).is_file() for n in TOKENIZERS)

def installed():
    result = []
    for p in sorted(MODELS.glob("*")):
        if p.is_dir() and (p/"metadata.json").is_file() and model_files_present(p):
            try:
                m = json.loads((p/"metadata.json").read_text(encoding="utf-8"))
                a,b = m["from_code"],m["to_code"]
                if a in LANGS and b in LANGS and p.name == f"{a}-{b}": result.append((a,b))
            except (ValueError,KeyError,OSError): pass
    return result

def route(a,b,edges=None):
    if a==b: return [a]
    edges=installed() if edges is None else edges
    q=deque([[a]]); seen={a}
    while q:
        path=q.popleft()
        for x,y in edges:
            if x!=path[-1] or y in seen: continue
            if y==b: return path+[y]
            seen.add(y); q.append(path+[y])
    return None

def detect(text):
    from langdetect import detect_langs, DetectorFactory
    DetectorFactory.seed=0
    matches=detect_langs(text)
    for m in matches:
        lang={"zh-cn":"zh","zh-tw":"zh"}.get(m.lang,m.lang)
        if lang in LANGS and m.prob>=0.55: return lang
    raise ValueError("Không xác định chắc chắn ngôn ngữ. Hãy chọn ngôn ngữ nguồn.")

def segments(line):
    # Explicit local sentence chunking; long runs subsequently token-split.
    return [s for s in re.split(r"(?<=[.!?。！？])\s+|(?<=[。！？])(?=\S)", line) if s.strip()]

class BPETokenizer:
    def __init__(self, path, source, target):
        from sacremoses import MosesTokenizer, MosesDetokenizer, MosesPunctNormalizer
        from subword_nmt.apply_bpe import BPE
        self.normalizer = MosesPunctNormalizer(lang=source)
        self.tokenizer = MosesTokenizer(lang=source)
        self.detokenizer = MosesDetokenizer(lang=target)
        with path.open(encoding="utf-8") as codes:
            self.bpe = BPE(codes)

    def encode(self, text, out_type=str):
        return self.bpe.segment_tokens(self.tokenizer.tokenize(self.normalizer.normalize(text)))

    def decode(self, tokens):
        return self.detokenizer.detokenize(" ".join(tokens).replace("@@ ", "").split())

@lru_cache(maxsize=4)
def load(a,b):
    import ctranslate2 as ct
    import sentencepiece as sp
    base=MODELS/f"{a}-{b}"
    meta=json.loads((base/"metadata.json").read_text(encoding="utf-8"))
    if (base/"sentencepiece.model").is_file():
        tok=sp.SentencePieceProcessor(model_file=str(base/"sentencepiece.model"))
    else:
        tok=BPETokenizer(base/"bpe.model",a,b)
    # Argos es-en 1.9 produces repeated tokens with the int8 CPU path on older Xeons.
    precision = "float32" if (a,b) == ("es","en") else "auto"
    t=ct.Translator(str(base/"model"),device="cpu",compute_type=precision,inter_threads=1,intra_threads=max(1,min(4,os.cpu_count() or 1)))
    return tok,t,meta.get("target_prefix","")

def one_step(text,a,b):
    tok,t,prefix = load(a,b)
    output=[]
    for line in text.split("\n"):
        if not line.strip(): output.append(line); continue
        chunks=[]
        for s in segments(line):
            ids=tok.encode(s,out_type=str)
            chunks.extend(ids[i:i+240] for i in range(0,len(ids),240))
        if not chunks: output.append(""); continue
        kwargs={"beam_size":4,"max_decoding_length":380,"max_batch_size":512,"batch_type":"tokens","replace_unknowns":True,"length_penalty":0.2}
        if prefix: kwargs["target_prefix"]=[[prefix] for _ in chunks]
        results=t.translate_batch(chunks,**kwargs)
        words=[]
        for item in results:
            tokens=item.hypotheses[0]
            if prefix and tokens and tokens[0]==prefix: tokens=tokens[1:]
            # The source tokenizer may leave word markers on unknown target pieces.
            words.append(tok.decode(tokens).replace("▁", " ").strip())
        output.append("".join(words) if b in ("zh","ja") else " ".join(words))
    return "\n".join(output)

def translate(text, source, target):
    if not text.strip(): raise ValueError("Hãy nhập nội dung cần dịch.")
    if len(text)>12000: raise ValueError("Tối đa 12.000 ký tự mỗi lượt.")
    if source=="auto":
        try: source=detect(text)
        except Exception: raise ValueError("Không nhận diện được ngôn ngữ. Hãy chọn ngôn ngữ nguồn.")
    if source not in LANGS or target not in LANGS: raise ValueError("Ngôn ngữ không hợp lệ.")
    r=route(source,target)
    if not r: raise ValueError("Chưa có model cho chiều dịch này. Cài gói ngôn ngữ trong mục Models.")
    with LOCK:
        for a,b in zip(r,r[1:]): text=one_step(text,a,b)
    return {"text":text,"source":source,"target":target,"route":r}

def download(url, dest, progress=lambda x:None):
    allowed={"argos-net.com","raw.githubusercontent.com"}
    if urlparse(url).scheme!="https" or urlparse(url).hostname not in allowed: raise ValueError("Nguồn tải không hợp lệ")
    request = urllib.request.Request(url, headers={"User-Agent": "TesseTranslate/1.0"})
    try:
        response = urllib.request.urlopen(request, timeout=45)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Máy chủ {urlparse(url).hostname} từ chối tải (HTTP {exc.code}). Hãy thử lại sau.") from exc
    except urllib.error.URLError as exc:
        if getattr(exc.reason, "winerror", None) == 10013:
            raise ValueError("Kết nối Internet bị chặn (WinError 10013). Hãy đóng ứng dụng và mở lại TesseTranslate.exe trực tiếp trên Windows, hoặc đặt gói Argos vào thư mục models rồi thử lại.") from exc
        raise ValueError(f"Không kết nối được tới {urlparse(url).hostname}. Kiểm tra Internet rồi thử lại.") from exc
    with response as res, open(dest,"wb") as f:
        if urlparse(res.geturl()).scheme!="https" or urlparse(res.geturl()).hostname not in allowed: raise ValueError("Nguồn chuyển hướng không hợp lệ")
        total=int(res.headers.get("Content-Length") or 0); n=0
        while True:
            chunk=res.read(1024*1024)
            if not chunk: break
            f.write(chunk); n+=len(chunk)
            if n>2*1024**3: raise ValueError("Gói quá lớn")
            progress(f"{n//1048576} MB"+(f" / {total//1048576} MB" if total else ""))
        if total and n != total:
            raise ValueError("Gói tải về chưa đầy đủ. Hãy thử lại.")

def get_archive(a, b, tmp, progress):
    # Prefer the newest local Argos package. Validate it before installation.
    packages = {}
    for path in MODELS.glob(f"translate-{a}_{b}-*"):
        if path.is_file() and path.suffix.lower() in (".zip", ".argosmodel"):
            version = path.stem.rsplit("-", 1)[-1]
            if re.fullmatch(r"\d+(?:[_.]\d+)*", version):
                packages[tuple(map(int, re.split(r"[_.]", version)))] = path
    if packages:
        archive = packages[max(packages)]
        progress(f"Đang cài từ {archive.name}...")
        return archive

    progress("Đang lấy danh mục gói...")
    download(INDEX,tmp/"index.json")
    entries=json.loads((tmp/"index.json").read_text(encoding="utf-8"))
    match=next((e for e in entries if e.get("from_code")==a and e.get("to_code")==b),None)
    if not match: raise ValueError(f"Không tìm thấy gói {a} → {b}")
    url=next((u for u in match["links"] if urlparse(u).hostname=="argos-net.com"),None)
    if not url: raise ValueError("Không tìm thấy nguồn tải HTTPS.")
    progress(f"Đang tải {a} → {b}...")
    archive=tmp/"pack.zip"
    download(url,archive,progress)
    return archive

def install_pair(a,b,progress=print):
    if a not in LANGS or b not in LANGS or a==b: raise ValueError("Cặp ngôn ngữ không hợp lệ.")
    if (a,b) in installed(): return
    MODELS.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODELS) as tmp:
        tmp=Path(tmp)
        archive=get_archive(a,b,tmp,progress)
        dest=tmp/"extract"; dest.mkdir()
        with zipfile.ZipFile(archive) as z:
            # Only extract files needed by CTranslate2; discard optional NLP resources.
            meta_names=[n for n in z.namelist() if n.endswith("/metadata.json") or n=="metadata.json"]
            if len(meta_names)!=1: raise ValueError("Cấu trúc gói không hợp lệ.")
            prefix=meta_names[0][:-len("metadata.json")]
            total=0
            for info in z.infolist():
                if info.is_dir() or not info.filename.startswith(prefix): continue
                name=info.filename[len(prefix):]
                if name not in ("metadata.json",*TOKENIZERS,"README.md","LICENSE") and not name.startswith("model/"): continue
                target=(dest/name).resolve()
                if not target.is_relative_to(dest.resolve()): raise ValueError("Đường dẫn gói không an toàn.")
                total+=info.file_size
                if total>3*1024**3: raise ValueError("Gói giải nén quá lớn.")
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as src,open(target,"wb") as out: shutil.copyfileobj(src,out)
        meta=json.loads((dest/"metadata.json").read_text(encoding="utf-8"))
        if (meta.get("from_code"),meta.get("to_code"))!=(a,b) or not model_files_present(dest):
            raise ValueError("Gói model không tương thích với SentencePiece hoặc BPE / CTranslate2.")
        with LOCK:
            final=MODELS/f"{a}-{b}"
            if final.exists(): shutil.rmtree(final)
            dest.rename(final); load.cache_clear()
        progress("Đã cài gói.")

VOICE_EXE = ROOT / "voice" / "tesse-voice.exe"
VOICE_MODELS={"vi":"vi","en":"en-ru-uk","zh":"zh","es":"en-es-it-pt","fr":"fr-de"}

def native_voice():
    return sys.platform == "win32" and VOICE_EXE.is_file()

def voice_status():
    if native_voice():
        return list(VOICE_MODELS)
    try:
        return json.loads((MODELS/"voice.json").read_text(encoding="utf-8")) if importlib.util.find_spec("tinyasr") else []
    except (OSError,ValueError): return []

def prepare_voice(progress=print):
    if sys.platform == "win32":
        if not native_voice() and not getattr(sys, "frozen", False):
            subprocess.run([sys.executable, ROOT / "build_voice.py"], check=True)
        if not native_voice():
            raise ValueError("Thiếu thư mục voice. Hãy giải nén đầy đủ bản Windows.")
        progress("TinyASR đã sẵn sàng cho tiếng Việt, Anh, Trung, Tây Ban Nha và Pháp.")
        return
    # Explicit online model preparation. Runtime always passes offline=True.
    from tinyasr import Model
    done=[]
    for lang,pack in VOICE_MODELS.items():
        progress(f"Đang tải TinyASR {lang}...")
        Model(pack,threads=2)
        done.append(lang)
    MODELS.mkdir(parents=True,exist_ok=True)
    (MODELS/"voice.json").write_text(json.dumps(done))
    progress("TinyASR đã sẵn sàng.")

@lru_cache(maxsize=2)
def voice_model(lang):
    from tinyasr import Model
    return Model(VOICE_MODELS[lang],threads=2,offline=True)

def voice_pcm(data):
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                raise ValueError("Yêu cầu WAV mono PCM 16 bit, 16 kHz.")
            frames = wav.getnframes()
            if not 0 < frames <= 60 * 16000:
                raise ValueError("Bản ghi phải có âm thanh và dài tối đa 60 giây.")
            pcm = wav.readframes(frames)
            if len(pcm) != frames * 2:
                raise ValueError("Bản ghi bị thiếu dữ liệu.")
            return pcm
    except (wave.Error, EOFError) as exc:
        raise ValueError("Tệp WAV không hợp lệ.") from exc

def transcribe(data,lang):
    if lang not in voice_status() and not (lang == "auto" and native_voice()):
        raise ValueError("TinyASR chưa hỗ trợ ngôn ngữ nguồn này. Xem danh sách trong Models.")
    pcm = voice_pcm(data)
    if native_voice():
        with LOCK:
            try:
                result = subprocess.run([VOICE_EXE, lang], input=pcm, capture_output=True,
                                        timeout=90, creationflags=subprocess.CREATE_NO_WINDOW)
            except subprocess.TimeoutExpired as exc:
                raise ValueError("Nhận dạng quá lâu. Vui lòng thử đoạn ngắn hơn.") from exc
        if result.returncode:
            raise RuntimeError("TinyASR không thể xử lý bản ghi.")
        detected, _, text = result.stdout.decode("utf-8").partition("\n")
        if text.strip() and detected not in VOICE_MODELS:
            raise RuntimeError("TinyASR trả về mã ngôn ngữ không hợp lệ.")
        return {"text": text.strip(), "source": detected or None}
    with LOCK,tempfile.TemporaryDirectory() as d:
        p=Path(d)/"recording.wav"; p.write_bytes(data)
        return {"text": voice_model(lang).transcribe(str(p),language=lang).text, "source":lang}
