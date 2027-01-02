import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from app.rig_renderer import rig_character_image, load_character_rig, _rotate_chain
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

    def test_bind_pose_chooses_front_facing_first_full_body_not_profile(self):\n        entries = [\n            {"file":"profile.png","width":55,"height":220,"bbox":{"top":4,"left":130}},\n            {"file":"front.png","width":82,"height":220,"bbox":{"top":4,"left":22}},\n            {"file":"expression.png","width":150,"height":120,"bbox":{"top":250,"left":12}},\n        ]\n        self.assertEqual(_choose_pose(entries, "walk", 0)["file"], "front.png")\n\n    def test_manifest_loads_installed_pose_sprites(self):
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

    def test_child_forearm_inherits_parent_upper_arm_transform(self):\n        layer = Image.new("RGBA", (100, 220), (0, 0, 0, 0))\n        ImageDraw.Draw(layer).rectangle((70, 90, 90, 115), fill=(255, 0, 0, 255))\n        rig = load_character_rig("yamin")\n        deltas = {"right_upper_arm": -55, "right_forearm": 0}\n        inherited = _rotate_chain(layer, "right_forearm", rig["landmarks"], layer.size, deltas)\n        local_only = _rotate_chain(layer, "right_forearm", rig["landmarks"], layer.size, {"right_forearm": 0})\n        self.assertNotEqual(inherited.getbbox(), local_only.getbbox())\n\n    def test_bone_rig_is_attached_and_rotates_real_character_pixels(self):
        source = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
        draw = ImageDraw.Draw(source)
        draw.ellipse((16, 4, 84, 74), fill=(245, 190, 155, 255))
        draw.rectangle((34, 70, 66, 154), fill=(245, 220, 20, 255))
        draw.line((34, 78, 22, 110, 15, 132), fill=(245, 220, 20, 255), width=10)
        draw.line((66, 78, 78, 110, 85, 132), fill=(245, 220, 20, 255), width=10)
        draw.line((42, 150, 40, 182, 38, 210), fill=(120, 120, 120, 255), width=12)
        draw.line((58, 150, 60, 182, 62, 210), fill=(120, 120, 120, 255), width=12)
        rig = load_character_rig("yamin")
        self.assertIsNotNone(rig)
        self.assertEqual(len(rig.get("bones", [])), 13)
        neutral = rig_character_image(source, "yamin", "idle", rig=rig)
        walking = rig_character_image(source, "yamin", "walk", phase=0.7, rig=rig)
        self.assertEqual(neutral.size, source.size)
        self.assertNotEqual(list(neutral.getdata()), list(walking.getdata()))
        self.assertGreater(neutral.getbbox()[2], 0)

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
