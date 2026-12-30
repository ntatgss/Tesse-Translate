"""Loopback-only HTTP app; all browser assets are bundled locally."""
import argparse, json, threading, webbrowser, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import engine
import tts
WEB=Path(__file__).resolve().parent/"web"
STATE={"running":False,"message":"","error":""}
STATE_LOCK=threading.Lock()
def start_install(langs):
    with STATE_LOCK:
        if STATE["running"]: raise ValueError("Đang có một lượt cài đặt.")
        STATE.update(running=True,message="Chuẩn bị...",error="")
    def run():
        def progress(message):
            with STATE_LOCK: STATE["message"]=message
        try:
            for lang in langs:
                if lang=="en": continue
                for a,b in [("en",lang),(lang,"en")]: engine.install_pair(a,b,progress)
            progress("Đã cài đặt. Có thể sử dụng offline.")
        except Exception as e:
            with STATE_LOCK: STATE["error"]=str(e)
        finally:
            with STATE_LOCK: STATE["running"]=False
    threading.Thread(target=run,daemon=True).start()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def response(self,code,data,ctype="application/json; charset=utf-8"):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(data)
    def local(self):
        host=self.headers.get("Host",""); allowed={f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}
        origin=self.headers.get("Origin")
        return host in allowed and (not origin or origin in {"http://"+h for h in allowed})
    def do_GET(self):
        if not self.local(): return self.response(403,{"error":"Local access only"})
        if self.path=="/api/status":
            with STATE_LOCK: state=STATE.copy()
            return self.response(200,{"languages":engine.LANGS,"installed":engine.installed(),"voice":engine.voice_status(),"voiceAuto":engine.native_voice(),"tts":tts.settings(),"install":state,"runtime":all(engine.importlib.util.find_spec(p) for p in ["ctranslate2","sentencepiece","langdetect"])})
        files={"/":("index.html","text/html"),"/style.css":("style.css","text/css"),"/app.js":("app.js","text/javascript")}
        if self.path in files:
            name,mime=files[self.path];return self.response(200,(WEB/name).read_bytes(),mime+"; charset=utf-8")
        self.response(404,{"error":"Not found"})
    def do_POST(self):
        if not self.local(): return self.response(403,{"error":"Local access only"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<1 or size>26*1024**2: raise ValueError("Dữ liệu không hợp lệ.")
            data=self.rfile.read(size)
            if self.path.startswith("/api/voice?lang="):
                return self.response(200,engine.transcribe(data,self.path.split("=",1)[1]))
            body=json.loads(data)
            if not isinstance(body,dict):
                raise ValueError("Yêu cầu phải là một đối tượng JSON.")
            if self.path=="/api/tts":
                audio = tts.synthesize(body.get("text"), body.get("voice"), body.get("lang", "vi"))
                return self.response(200, audio, "audio/wav")
            if self.path=="/api/translate":
                if not all(isinstance(body.get(key),str) for key in ("text","source","target")):
                    raise ValueError("Nội dung và mã ngôn ngữ phải là chuỗi.")
                return self.response(200,engine.translate(body["text"],body["source"],body["target"]))
            if self.path=="/api/install":
                langs=body.get("languages",[])
                if not isinstance(langs,list) or not langs or len(langs)>5 or any(x not in engine.LANGS for x in langs): raise ValueError("Chọn tối đa 5 ngôn ngữ.")
                start_install(langs);return self.response(202,{"ok":True})
            return self.response(404,{"error":"Not found"})
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError): return
        except (ValueError,KeyError,TypeError,ModuleNotFoundError) as e: return self.response(400,{"error":str(e)})
        except Exception as e: return self.response(500,{"error":f"Không thể xử lý: {e}"})
def main():
    import multiprocessing
    multiprocessing.freeze_support()
    # Redirected output on Windows can default to a legacy code page.
    if sys.stdout and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8765);p.add_argument("--no-browser",action="store_true")
    p.add_argument("--prepare",nargs="+",choices=list(engine.LANGS));p.add_argument("--voice",action="store_true");args=p.parse_args()
    if args.prepare:
        for lang in args.prepare:
            if lang!="en":
                engine.install_pair("en",lang);engine.install_pair(lang,"en")
        print("Kiểm tra inference hai chiều...")
        for lang in args.prepare:
            if lang!="en":
                print(engine.translate("Hello.", "en",lang)["text"])
                if lang == "vi": print(engine.translate("Xin chào.", "vi","en")["text"])
        if not args.voice:return
    if args.voice:
        engine.prepare_voice();return
    http=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    url=f"http://127.0.0.1:{http.server_port}"
    print(f"Tesse Translate: {url}",flush=True)
    if not args.no_browser:threading.Timer(.6,lambda:webbrowser.open(url)).start()
    try:http.serve_forever()
    except KeyboardInterrupt:pass
    finally:http.server_close()
if __name__=="__main__":main()
