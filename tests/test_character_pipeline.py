import unittest
from pathlib import Path

from app.main import ALL_CHARACTERS, ROOT
from app.sprite_engine import build_sprite_library
from app.character_renderer import _choose_pose
from app.rig_renderer import rig_character_image, load_character_rig
from PIL import Image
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

    def test_all_nine_real_character_sprites_render_through_their_rigs(self):
        results = {item["character_id"]: item for item in self.manifest["results"]}
        self.assertEqual(len(results), 9)
        for character_id, result in results.items():
            with self.subTest(character=character_id):
                entry = _choose_pose(result["sprites"], "idle", 0.0)
                sprite_path = (self.static_root / "generated_sprites" /
                               character_id / entry["file"])
                with Image.open(sprite_path) as source:
                    sprite = source.convert("RGBA").copy()
                ratio = min(240 / max(1, sprite.height), 200 / max(1, sprite.width))
                sprite = sprite.resize((max(1, round(sprite.width * ratio)),
                                         max(1, round(sprite.height * ratio))),
                                        Image.Resampling.LANCZOS)
                rig = load_character_rig(character_id)
                self.assertEqual(rig["calibration_status"],
                                 "reference_sheet_calibrated_front_bind_pose")
                rendered = rig_character_image(sprite, character_id, "walk",
                                                phase=0.35, rig=rig)
                self.assertEqual(rendered.size, sprite.size)
                self.assertIsNotNone(rendered.getbbox())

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
