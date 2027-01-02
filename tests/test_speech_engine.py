import io
import tempfile
import unittest
import wave
from unittest.mock import patch

from app.speech_engine import build_lip_sync, generate_story_audio, infer_emotion


def fake_wav():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(44100)
        out.writeframes(b"\x00\x00" * 4410)
    return buffer.getvalue()


class FakeResponse:
    ok = True
    status_code = 200
    content = fake_wav()
    text = ""


class SpeechEngineTests(unittest.TestCase):
    def test_emotion_detection(self):
        self.assertEqual(infer_emotion("সে রেগে গিয়ে চিৎকার করল"), "angry")
        self.assertEqual(infer_emotion("আমি আসছি"), "neutral")

    def test_bengali_lip_sync_is_timed_and_bounded(self):
        cues = build_lip_sync("আমি ভালো আছি।", 250, 1000)
        self.assertTrue(cues)
        self.assertEqual(cues[0]["start_ms"], 250)
        self.assertLessEqual(cues[-1]["end_ms"], 1250)
        self.assertIn(cues[0]["mouth"], {"open", "round", "closed", "narrow", "mid"})

    @patch("app.speech_engine.requests.post", return_value=FakeResponse())
    def test_generates_combined_audio_and_per_line_timeline(self, post):
        rows = [
            {"speaker_label": "ইয়ামিন", "voice_slot": "yamin", "visual_character": "yamin", "text": "আমি যাব।", "source_line": 1},
            {"speaker_label": "ফয়সাল মামা", "voice_slot": "faisal", "visual_character": "faisal", "text": "দাঁড়াও।", "source_line": 2},
        ]
        with tempfile.TemporaryDirectory() as folder:
            result = generate_story_audio(rows, {"yamin": "voice-y", "faisal": "voice-f"},
                                          "test-key", output_dir=folder)
            self.assertEqual(result["segment_count"], 2)
            self.assertTrue(result["audio_path"].endswith(".wav"))
            with wave.open(result["audio_path"], "rb") as audio:
                self.assertEqual(audio.getnchannels(), 1)
                self.assertEqual(audio.getframerate(), 44100)
            self.assertEqual(post.call_count, 2)
            self.assertEqual(result["segments"][1]["voice_slot"], "faisal")
            self.assertEqual(result["segments"][0]["visual_character"], "yamin")

    def test_missing_voice_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Voice ID"):
                generate_story_audio([{"speaker_label": "ইয়ামিন", "voice_slot": "yamin", "text": "হ্যালো"}],
                                     {}, "test-key", output_dir=folder)


if __name__ == "__main__":
    unittest.main()
