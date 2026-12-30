import io
import unittest
import wave
from unittest.mock import patch

import engine


def recording(pcm, rate=16000):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, rate, 0, "NONE", ""))
        audio.writeframes(pcm)
    return buffer.getvalue()


class VoiceTests(unittest.TestCase):
    def test_wav_validation(self):
        for data in (b"not audio", recording(b""), recording(bytes(320), 8000),
                     recording(bytes(320))[:-4], recording(bytes(32000 * 60 + 2))):
            with self.assertRaises(ValueError):
                engine.voice_pcm(data)

    def test_one_minute(self):
        pcm = bytes(32000 * 60)
        self.assertEqual(engine.voice_pcm(recording(pcm)), pcm)

    @patch.object(engine, "native_voice", return_value=True)
    def test_default_languages(self, native):
        self.assertEqual(set(engine.voice_status()), {"vi", "en", "zh", "es", "fr"})
        with self.assertRaises(ValueError):
            engine.transcribe(recording(bytes(320)), "de")

    @patch.object(engine, "native_voice", return_value=True)
    @patch.object(engine.subprocess, "CREATE_NO_WINDOW", 0, create=True)
    @patch.object(engine.subprocess, "run")
    def test_auto_speech(self, run, native):
        run.return_value.returncode = 0
        run.return_value.stdout = "vi\nXin chào.\n".encode()
        pcm = bytes(32000)
        self.assertEqual(engine.transcribe(recording(pcm), "auto"),
                         {"source": "vi", "text": "Xin chào."})
        self.assertEqual(run.call_args.kwargs["input"], pcm)
        run.return_value.stdout = b""
        self.assertEqual(engine.transcribe(recording(pcm), "auto"),
                         {"source": None, "text": ""})
