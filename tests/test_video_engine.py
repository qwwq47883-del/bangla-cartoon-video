import unittest

from pathlib import Path
import json
import tempfile

from PIL import Image, ImageDraw

from app.video_engine import action_for_character, build_video_manifest, _svg_overlay, render_story_video


class VideoEngineTests(unittest.TestCase):
    def test_builds_bounded_manifest_with_environment_defaults(self):
        manifest = build_video_manifest([
            {"scene_number": 1, "narration": "ইয়ামিন বাড়িতে গেল", "characters": ["yamin"],
             "source_line_start": 1, "source_line_end": 2, "environment": []},
            {"scene_number": 2, "narration": "বৃষ্টি শুরু হলো", "characters": [],
             "source_line_start": 3, "source_line_end": 4,
             "environment": [{"code": "rain"}]},
        ], total_seconds=20)
        self.assertEqual(manifest["scene_count"], 2)
        self.assertEqual(manifest["duration_seconds"], 20)
        self.assertEqual(manifest["scenes"][0]["environment"], "day")
        self.assertEqual(manifest["scenes"][1]["environment"], "rain")
        self.assertEqual(manifest["scenes"][0]["actions"], [])
        self.assertEqual(manifest["render_type"], "joint_rigged_character_art_environment_and_lip_sync")
        self.assertTrue(manifest["character_art_animation"])
        self.assertFalse(manifest["artwork_lip_sync"])
        self.assertTrue(manifest["visual_review_required"])
        self.assertTrue(any("mask" in item for item in manifest["limitations"]))

    def test_motion_targets_only_the_assigned_character(self):
        actions = [
            {"code": "walk", "target_character": "yamin"},
            {"code": "gesture", "target_character": "sharmin"},
        ]
        self.assertEqual(action_for_character(actions, "yamin", "yamin"), "walk")
        self.assertEqual(action_for_character(actions, "faisal", "yamin"), "idle")
        self.assertEqual(action_for_character(actions, "sharmin", "yamin"), "gesture")

    def test_untargeted_motion_falls_back_only_to_first_character(self):
        actions = [{"code": "sit"}]
        self.assertEqual(action_for_character(actions, "yamin", "yamin"), "sit")
        self.assertEqual(action_for_character(actions, "faisal", "yamin"), "idle")

    def test_rejects_empty_storyboard(self):
        with self.assertRaisesRegex(ValueError, "দৃশ্য"):
            build_video_manifest([])

    def test_overlay_escapes_untrusted_story_text(self):
        svg = _svg_overlay(1, '<script>alert("x")</script>', ["yamin"], 0.5).decode()
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)

    def test_duration_is_capped(self):
        manifest = build_video_manifest([{"narration": "লম্বা গল্প"}], total_seconds=9999)
        self.assertLessEqual(manifest["duration_seconds"], 300)

    def test_renders_real_mp4_with_character_art_and_timed_mouth(self):
        with tempfile.TemporaryDirectory() as folder:
            generated = Path(folder) / "generated_sprites"
            sprite_dir = generated / "yamin"
            sprite_dir.mkdir(parents=True)
            sprite = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
            draw = ImageDraw.Draw(sprite)
            draw.ellipse((22, 5, 78, 70), fill=(245, 190, 155, 255))
            draw.rectangle((28, 70, 72, 155), fill=(245, 220, 20, 255))
            draw.rectangle((30, 155, 48, 215), fill=(120, 120, 120, 255))
            draw.rectangle((52, 155, 70, 215), fill=(120, 120, 120, 255))
            sprite.save(sprite_dir / "pose.png")
            (generated / "manifest.json").write_text(json.dumps({
                "results": [{"character_id": "yamin", "sprites": [
                    {"file": "pose.png", "width": 100, "height": 220}
                ]}]
            }), encoding="utf-8")
            segments = [{
                "visual_character": "yamin", "start_ms": 0, "end_ms": 8000,
                "lip_sync": [{"start_ms": 0, "end_ms": 8000, "mouth": "open"}]
            }]
            result = render_story_video([{
                "scene_number": 1, "narration": "ইয়ামিন হাঁটতে হাঁটতে কথা বলল",
                "characters": ["yamin"], "actions": [{"code": "walk"}],
                "environment": []
            }], total_seconds=8, speech_segments=segments, static_root=folder)
            path = Path("/tmp/bangla-cartoon-renders") / (result["video_id"] + ".mp4")
            try:
                self.assertTrue(path.is_file())
                self.assertGreater(path.stat().st_size, 1000)
                self.assertEqual(path.read_bytes()[4:8], b"ftyp")
                self.assertTrue(result["characters_animated"])
                self.assertEqual(result["character_ids_animated"], ["yamin"])
                self.assertTrue(result["artwork_lip_sync"])
            finally:
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
