import io
import unittest
from unittest.mock import patch
import wave

import numpy as np
import tts


LANGUAGES = {"vi": "Mai Anh", "en": "Lessac", "zh": "MeloTTS", "es": "DaveFX", "fr": "SIWIS"}
CHOICES = {lang: [{"name": name}] for lang, name in LANGUAGES.items()}
ALTERNATES = {"en": "Ryan", "zh": "Chaowen", "es": "SHARVARD", "fr": "Tom"}
for lang, name in ALTERNATES.items():
    CHOICES[lang].append({"name": name})


@patch.object(tts, "settings", return_value={"choices": CHOICES, "languages": LANGUAGES})
class TTSTests(unittest.TestCase):
    def test_invalid_input(self, settings):
        for text in (None, "", " ", "a" * 257):
            with self.assertRaises(ValueError):
                tts.synthesize(text, "Mai Anh")

    def test_unknown_voice(self, settings):
        with self.assertRaises(ValueError):
            tts.synthesize("Xin chào", "../example.wav")
        with self.assertRaises(ValueError):
            tts.synthesize("Bonjour", "Lessac", "fr")

    def test_unavailable_language(self, settings):
        for lang in (None, [], "../en", "de", "auto"):
            with self.assertRaises(ValueError):
                tts.synthesize("Hello", lang=lang)

    @patch.object(tts, "load_vits")
    def test_bundled_voices(self, load, settings):
        for lang in ("en", "zh", "es", "fr"):
            with self.subTest(lang=lang):
                audio = load.return_value.generate.return_value
                audio.sample_rate = 44100 if lang == "zh" else 22050
                audio.samples = [0., 0.5, -0.5]
                result = tts.synthesize(" Test ", lang=lang)
                load.assert_called_with(LANGUAGES[lang])
                load.return_value.generate.assert_called_with("Test", sid=0)
                with wave.open(io.BytesIO(result)) as wav:
                    self.assertEqual(wav.getparams()[:4], (1, 2, audio.sample_rate, 3))
                self.assertEqual(result, tts.synthesize("Test", LANGUAGES[lang], lang))

    @patch.object(tts, "load_vits")
    def test_alternate_voice(self, load, settings):
        audio = load.return_value.generate.return_value
        audio.sample_rate = 22050
        audio.samples = [0., 0.5, -0.5]
        for lang, voice in ALTERNATES.items():
            with self.subTest(lang=lang):
                tts.synthesize("Test", voice, lang)
                load.assert_called_with(voice)
                load.return_value.generate.assert_called_with("Test", sid=1 if lang == "es" else 0)
        with self.assertRaises(ValueError):
            tts.synthesize("Test", "Tom", "en")

    @patch.object(tts, "load_vits")
    def test_empty_audio(self, load, settings):
        load.return_value.generate.return_value.samples = []
        with self.assertRaises(ValueError):
            tts.synthesize("Hello", lang="en")

    @patch.object(tts, "load_model")
    def test_wave_format(self, load, settings):
        load.return_value.sample_rate = 48000
        load.return_value.infer.return_value = np.array([0., 0.5, -0.5])
        result = tts.synthesize("Xin chào", "Mai Anh")
        load.return_value.infer.assert_called_once_with("Xin chào", voice="Mai Anh")
        with wave.open(io.BytesIO(result)) as wav:
            self.assertEqual(wav.getparams()[:4], (1, 2, 48000, 3))


class SpeechLevelTests(unittest.TestCase):
    def test_quiet_and_loud_voices_match_despite_pauses(self):
        tone = np.sin(np.arange(16000) * 2 * np.pi * 200 / 16000)
        quiet = tts.balance_speech(np.pad(0.025 * tone, (0, 16000)), 16000)
        loud = tts.balance_speech(0.35 * tone, 16000)
        np.testing.assert_allclose(quiet[:16000], loud, atol=1e-6)
        self.assertAlmostEqual(10 * np.log10(np.mean(loud**2)), -19, places=1)
        self.assertFalse(quiet[16000:].any())

    def test_silence_and_peak_limit(self):
        self.assertFalse(tts.balance_speech(np.zeros(16000), 16000).any())
        sample = np.full(16000, 0.02)
        sample[:2] = [1., -1.]
        output = tts.balance_speech(sample, 16000)
        self.assertLess(np.max(np.abs(output)), 0.97)
        self.assertGreater(output[0], 0.8)
        self.assertAlmostEqual(output[0], -output[1])
