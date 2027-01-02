import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from app.rig_renderer import rig_character_image, load_character_rig, _rotate_chain, extract_rig_parts
from app.character_renderer import (
    active_mouth_shape, draw_character, load_sprite_manifest, _choose_pose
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

    def test_bind_pose_chooses_front_facing_first_full_body_not_profile(self):
        entries = [
            {"file":"profile.png","width":55,"height":220,"bbox":{"top":4,"left":130}},
            {"file":"front.png","width":82,"height":220,"bbox":{"top":4,"left":22}},
            {"file":"expression.png","width":150,"height":120,"bbox":{"top":250,"left":12}},
        ]
        self.assertEqual(_choose_pose(entries, "walk", 0)["file"], "front.png")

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

    def test_child_forearm_inherits_parent_upper_arm_transform(self):
        layer = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rectangle((70, 90, 90, 115), fill=(255, 0, 0, 255))
        rig = load_character_rig("yamin")
        deltas = {"right_upper_arm": -55, "right_forearm": 0}
        inherited = _rotate_chain(layer, "right_forearm", rig["landmarks"], layer.size, deltas)
        local_only = _rotate_chain(layer, "right_forearm", rig["landmarks"], layer.size, {"right_forearm": 0})
        self.assertNotEqual(inherited.getbbox(), local_only.getbbox())

    def test_bone_rig_is_attached_and_rotates_real_character_pixels(self):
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

    def test_all_registered_characters_have_reference_calibrated_art_rigs(self):
        ids = ["yamin", "faisal", "sharmin", "khala", "abdul_karim",
               "abdul_hakim", "muntaha_khala", "kulsum_afa", "petni"]
        source = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
        for character_id in ids:
            with self.subTest(character=character_id):
                rig = load_character_rig(character_id)
                self.assertEqual(rig["calibration_status"],
                                 "reference_sheet_calibrated_front_bind_pose")
                rendered = rig_character_image(source, character_id, "walk",
                                                phase=0.4, rig=rig)
                self.assertEqual(rendered.size, source.size)
        self.assertTrue(load_character_rig("khala")["static_lower_body"])
        self.assertTrue(load_character_rig("muntaha_khala")["static_lower_body"])
        self.assertTrue(load_character_rig("petni")["rear_hair_polygons"])

    def test_extract_rig_parts_exports_independent_transparent_layers(self):
        source = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
        draw = ImageDraw.Draw(source)
        draw.ellipse((16, 4, 84, 74), fill=(245, 190, 155, 255))
        draw.rectangle((34, 70, 66, 154), fill=(245, 220, 20, 255))
        draw.line((34, 78, 22, 110, 15, 132), fill=(245, 220, 20, 255), width=10)
        draw.line((66, 78, 78, 110, 85, 132), fill=(245, 220, 20, 255), width=10)
        # The fixture must contain leg pixels before asserting leg cutouts.
        draw.line((42, 150, 40, 182, 38, 210), fill=(120, 120, 120, 255), width=12)
        draw.line((58, 150, 60, 182, 62, 210), fill=(120, 120, 120, 255), width=12)
        rig = load_character_rig("yamin")
        from app.rig_renderer import extract_rig_parts
        parts = extract_rig_parts(source, rig)
        for required in ("head", "torso", "left_upper_arm", "left_forearm",
                         "right_upper_arm", "right_forearm", "left_thigh",
                         "left_shin", "right_thigh", "right_shin"):
            self.assertIn(required, parts)
            self.assertEqual(parts[required].size, source.size)
            self.assertIsNotNone(parts[required].getchannel("A").getbbox(), f"empty cutout layer: {required}")
        self.assertEqual(parts["head"].getpixel((0, 0))[3], 0)

    def test_every_registered_rig_exports_all_declared_parts(self):
        ids = ["yamin", "faisal", "sharmin", "khala", "abdul_karim",
               "abdul_hakim", "muntaha_khala", "kulsum_afa", "petni"]
        # Opaque synthetic canvas checks the export contract and mask geometry;
        # it does not claim visual accuracy against the real character artwork.
        for character_id in ids:
            with self.subTest(character=character_id):
                source = Image.new("RGBA", (200, 440), (180, 120, 90, 255))
                rig = load_character_rig(character_id)
                head = rig["landmarks"]["head"]
                x1, y1, x2, y2 = (round(head[0]*200), round(head[1]*440),
                                  round(head[2]*200), round(head[3]*440))
                draw = ImageDraw.Draw(source)
                draw.ellipse((x1+(x2-x1)*.08, y1+(y2-y1)*.02,
                              x1+(x2-x1)*.92, y1+(y2-y1)*.48),
                             fill=(35, 35, 35, 255))
                draw.ellipse((x1+(x2-x1)*.30, y1+(y2-y1)*.48,
                              x1+(x2-x1)*.40, y1+(y2-y1)*.62),
                             fill=(15, 15, 15, 255))
                draw.ellipse((x1+(x2-x1)*.60, y1+(y2-y1)*.48,
                              x1+(x2-x1)*.70, y1+(y2-y1)*.62),
                             fill=(15, 15, 15, 255))
                draw.ellipse((x1+(x2-x1)*.44, y1+(y2-y1)*.74,
                              x1+(x2-x1)*.56, y1+(y2-y1)*.88),
                             fill=(15, 15, 15, 255))
                if character_id == "sharmin":
                    draw.polygon([(100, 145), (135, 145), (155, 220),
                                  (132, 235), (104, 195)],
                                 fill=(20, 190, 180, 255))
                parts = extract_rig_parts(source, rig)
                for name in rig["parts_required"]:
                    self.assertIn(name, parts, f"{character_id}: missing {name}")
                    self.assertEqual(parts[name].size, source.size)
                    self.assertIsNotNone(
                        parts[name].getchannel("A").getbbox(),
                        f"{character_id}: empty {name} mask on opaque fixture"
                    )
                rendered = rig_character_image(source, character_id, "idle", 0.0, rig)
                self.assertEqual(rendered.size, source.size)
                self.assertIsNotNone(rendered.getchannel("A").getbbox())

    def test_cutout_never_invents_pixels_for_missing_source_limbs(self):
        source = Image.new("RGBA", (100, 220), (0, 0, 0, 0))
        draw = ImageDraw.Draw(source)
        draw.ellipse((16, 4, 84, 74), fill=(245, 190, 155, 255))
        draw.rectangle((34, 70, 66, 154), fill=(245, 220, 20, 255))
        rig = load_character_rig("yamin")
        from app.rig_renderer import extract_rig_parts
        parts = extract_rig_parts(source, rig)
        self.assertIsNone(parts["left_shin"].getchannel("A").getbbox())
        self.assertIsNone(parts["right_shin"].getchannel("A").getbbox())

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
