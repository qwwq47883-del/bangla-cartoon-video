import unittest
from PIL import Image

from app.rig_renderer import rig_character_image, load_character_rig


class NeutralBindPoseTests(unittest.TestCase):
    def test_all_registered_characters_preserve_exact_source_in_neutral_pose(self):
        source = Image.new("RGBA", (96, 240), (30, 120, 210, 255))
        for character_id in (
            "yamin", "faisal", "sharmin", "khala", "abdul_karim",
            "abdul_hakim", "muntaha_khala", "kulsum_afa", "petni",
        ):
            with self.subTest(character=character_id):
                rig = load_character_rig(character_id)
                self.assertIsNotNone(rig)
                rendered = rig_character_image(source, character_id, "idle", 0, rig)
                self.assertEqual(list(rendered.getdata()), list(source.getdata()))


if __name__ == "__main__":
    unittest.main()
