import unittest, threading, urllib.request, urllib.error, json, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine,app
from http.server import ThreadingHTTPServer
class EngineTests(unittest.TestCase):
    def test_route_direct(self):
        self.assertEqual(engine.route("vi","en",[("vi","en")]),["vi","en"])
    def test_pivot(self):
        self.assertEqual(engine.route("vi","ja",[("vi","en"),("en","ja")]),["vi","en","ja"])
    def test_unreachable(self):
        self.assertIsNone(engine.route("en","vi",[("vi","en")]))
    def test_reject_empty(self):
        with self.assertRaises(ValueError):engine.translate(" ","vi","en")
    def test_reject_long(self):
        with self.assertRaises(ValueError):engine.translate("a"*12001,"vi","en")
    def test_same_language(self):
        self.assertEqual(engine.translate("Xin chào","vi","vi")["text"],"Xin chào")
    def test_route_translation(self):
        with patch.object(engine,"installed",return_value=[("vi","en"),("en","ja")]),patch.object(engine,"one_step",side_effect=lambda t,a,b:t+"-"+b):
            self.assertEqual(engine.translate("text","vi","ja")["text"],"text-en-ja")
    def test_segment(self):
        self.assertEqual(engine.segments("Hello. World!"),["Hello.","World!"])

    def test_bpe_translation_package(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(engine, "MODELS", Path(tmp)):
            with zipfile.ZipFile(Path(tmp) / "translate-es_en-1_9.argosmodel", "w") as z:
                z.writestr("pack/metadata.json", json.dumps(dict(from_code="es", to_code="en")))
                z.writestr("pack/bpe.model", "#version: 0.2\nd e</w>\n")
                z.writestr("pack/model/model.bin", "model")
            engine.install_pair("es", "en", Mock())
            self.assertIn(("es", "en"), engine.installed())
            tok = engine.BPETokenizer(Path(tmp)/"es-en/bpe.model", "es", "en")
            self.assertEqual(tok.encode("de"), ["de"])
            self.assertEqual(tok.decode(["Goo@@", "d", "morning", "."]), "Good morning.")
    def test_target_word_markers(self):
        tok, translator = Mock(), Mock()
        tok.encode.return_value = ["▁Hello", "."]
        tok.decode.return_value = "▁Xin▁chào."
        translator.translate_batch.return_value = [Mock(hypotheses=[["▁Xin","▁chào","."]])]
        with patch.object(engine, "load", return_value=(tok, translator, "")):
            self.assertEqual(engine.one_step("Hello.", "en", "vi"), "Xin chào.")

    def write_package(self, folder, version, target="vi"):
        package = folder / f"translate-en_vi-{version}.zip"
        with zipfile.ZipFile(package, "w") as z:
            z.writestr("pack/metadata.json", json.dumps(dict(from_code="en", to_code=target)))
            z.writestr("pack/sentencepiece.model", "tokenizer")
            z.writestr("pack/model/model.bin", version)
            z.writestr("pack/stanza/unused.pt", "ignored")
        return package

    def test_prepare_offline(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(engine, "MODELS", Path(tmp)), \
                patch.object(engine, "download") as download:
            self.write_package(Path(tmp), "1_9")
            archive = self.write_package(Path(tmp), "1_10")
            engine.install_pair("en", "vi", Mock())
            self.assertEqual(engine.installed(), [("en","vi")])
            self.assertTrue(archive.is_file())
            model = Path(tmp) / "en-vi"
            self.assertEqual((model / "model/model.bin").read_bytes(), b"1_10")
            self.assertFalse((model / "stanza").exists())
            download.assert_not_called()

    def test_reject_mislabeled_local_model(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(engine, "MODELS", Path(tmp)):
            self.write_package(Path(tmp), "1_9", target="fr")
            with self.assertRaises(ValueError):
                engine.install_pair("en", "vi", Mock())
            self.assertFalse((Path(tmp) / "en-vi").exists())

    def test_download_identifies_app(self):
        with tempfile.TemporaryDirectory() as tmp, patch("urllib.request.urlopen") as open_url:
            response = open_url.return_value.__enter__.return_value
            response.geturl.return_value = "https://argos-net.com/v1/test.argosmodel"
            response.headers = {"Content-Length":"3"}
            response.read.side_effect = [b"zip", b""]
            dest = Path(tmp) / "pack.zip"
            engine.download(response.geturl.return_value, dest)
            self.assertEqual(dest.read_bytes(), b"zip")
            request = open_url.call_args.args[0]
            self.assertTrue(request.get_header("User-agent").startswith("TesseTranslate/"))

    def test_blocked_connection_explained(self):
        denied = PermissionError("blocked")
        denied.winerror = 10013
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError(denied)):
            with self.assertRaisesRegex(ValueError, "10013.*TesseTranslate.exe"):
                engine.download(engine.INDEX, "unused")
class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),app.Handler);cls.url=f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def test_ui(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertIn(b"Tesse Translate",r.read())
            self.assertIn("frame-ancestors 'none'",r.headers["Content-Security-Policy"])
    def test_missing_model(self):
        req=urllib.request.Request(self.url+"/api/translate",data=json.dumps({"text":"hello","source":"en","target":"vi"}).encode(),headers={"Content-Type":"application/json"})
        with patch.object(engine,"installed",return_value=[]):
            with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
            self.assertEqual(e.exception.code,400)
    def test_external_origin_blocked(self):
        req=urllib.request.Request(self.url+"/api/status",headers={"Origin":"https://example.com"})
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
        self.assertEqual(e.exception.code,403)
    def test_status(self):
        with urllib.request.urlopen(self.url+"/api/status") as r:self.assertIn("languages",json.load(r))
    def test_bad_body(self):
        for path, body in [("translate", {"text": None, "source":"vi", "target":"en"}), ("install", [])]:
            with self.subTest(path=path), self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(self.url+"/api/"+path, data=json.dumps(body).encode())
            self.assertEqual(error.exception.code, 400)
if __name__=="__main__":unittest.main()
