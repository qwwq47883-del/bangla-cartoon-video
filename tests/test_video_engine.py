import unittest

from pathlib import Path

from app.video_engine import build_video_manifest, _svg_overlay, render_story_video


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
        self.assertEqual(manifest["render_type"], "animated_character_pose_sprites_environment_and_lip_sync")
        self.assertTrue(manifest["character_art_animation"])
        self.assertFalse(manifest["artwork_lip_sync"])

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

    def test_renders_a_real_mp4_file(self):
        result = render_story_video([{"scene_number": 1, "narration": "পরীক্ষামূলক দৃশ্য",
                                      "characters": [], "environment": []}], total_seconds=8)
        path = Path("/tmp/bangla-cartoon-renders") / (result["video_id"] + ".mp4")
        try:
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 1000)
            self.assertEqual(path.read_bytes()[4:8], b"ftyp")
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
