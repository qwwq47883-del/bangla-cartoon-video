import unittest
from pathlib import Path

from app.main import ALL_CHARACTERS, ROOT
from app.sprite_engine import build_sprite_library
from app.video_engine import render_story_video


class RealCharacterPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.static_root = ROOT / "static"
        cls.manifest = build_sprite_library(ALL_CHARACTERS, cls.static_root)

    def test_main_reference_sheets_produce_full_pose_sprites(self):
        results = {item["character_id"]: item for item in self.manifest["results"]}
        for character_id in ("yamin", "faisal", "sharmin"):
            self.assertIn(character_id, results)
            self.assertGreaterEqual(results[character_id]["sprite_count"], 2,
                                    f"Walking pose cycle needs multiple sprites for {character_id}")

    def test_real_yamin_artwork_renders_with_synchronized_mouth_overlay(self):
        result = render_story_video([{
            "scene_number": 1,
            "narration": "ইয়ামিন হাঁটতে হাঁটতে কথা বলল।",
            "characters": ["yamin"],
            "actions": [{"code": "walk"}],
            "environment": []
        }], total_seconds=8, speech_segments=[{
            "visual_character": "yamin",
            "start_ms": 0,
            "end_ms": 8000,
            "lip_sync": [{"start_ms": 0, "end_ms": 8000, "mouth": "open"}]
        }], static_root=self.static_root)
        path = Path("/tmp/bangla-cartoon-renders") / (result["video_id"] + ".mp4")
        try:
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 1000)
            self.assertIn("yamin", result["character_ids_animated"])
            self.assertTrue(result["artwork_lip_sync"])
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
