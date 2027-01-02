import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from app.character_renderer import (
    active_mouth_shape, draw_character, load_sprite_manifest
)


class CharacterArtworkRendererTests(unittest.TestCase):
    def _fixture(self, root):
        generated = Path(root) / "generated_sprites"
        folder = generated / "yamin"
        folder.mkdir(parents=True)
        sprite = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
        draw = ImageDraw.Draw(sprite)
        draw.ellipse((22, 5, 78, 70), fill=(245, 190, 155, 255))
        draw.rectangle((28, 70, 72, 155), fill=(245, 220, 20, 255))
        draw.rectangle((30, 155, 48, 215), fill=(120, 120, 120, 255))
        draw.rectangle((52, 155, 70, 215), fill=(120, 120, 120, 255))
        sprite.save(folder / "pose.png")
        (generated / "manifest.json").write_text(json.dumps({
            "results": [{"character_id": "yamin", "sprites": [
                {"file": "pose.png", "width": 100, "height": 220}
            ]}]
        }), encoding="utf-8")
        return generated

    def test_manifest_loads_installed_pose_sprites(self):
        with tempfile.TemporaryDirectory() as folder:
            self._fixture(folder)
            library = load_sprite_manifest(folder)
            self.assertEqual(library["yamin"][0]["file"], "pose.png")

    def test_character_art_is_composited_and_mouth_changes_pixels(self):
        with tempfile.TemporaryDirectory() as folder:
            self._fixture(folder)
            entries = load_sprite_manifest(folder)["yamin"]
            closed = Image.new("RGBA", (640, 360), (255, 255, 255, 255))
            opened = closed.copy()
            self.assertTrue(draw_character(closed, folder, "yamin", entries, 0.0))
            self.assertTrue(draw_character(opened, folder, "yamin", entries, 0.0,
                                            speaking_shape="open"))
            self.assertNotEqual(list(closed.getdata()), list(opened.getdata()))

    def test_mouth_cue_tracks_the_active_speaker_only(self):
        segments = [{
            "visual_character": "yamin", "start_ms": 100, "end_ms": 500,
            "lip_sync": [{"start_ms": 100, "end_ms": 250, "mouth": "open"}]
        }]
        self.assertEqual(active_mouth_shape(segments, "yamin", 150), "open")
        self.assertIsNone(active_mouth_shape(segments, "faisal", 150))
        self.assertIsNone(active_mouth_shape(segments, "yamin", 600))


if __name__ == "__main__":
    unittest.main()
