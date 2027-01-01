import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app.sprite_engine import segment_sheet


class SpriteExtractionTests(unittest.TestCase):
    def test_green_sheet_extracts_separate_transparent_sprites(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "sheet.png"
            image = Image.new("RGB", (120, 70), (0, 233, 0))
            for y in range(10, 35):
                for x in range(10, 35):
                    image.putpixel((x, y), (240, 180, 120))
            for y in range(10, 35):
                for x in range(70, 95):
                    image.putpixel((x, y), (30, 60, 180))
            image.save(source)

            result = segment_sheet(source, root / "out", "demo", "ডেমো")
            self.assertEqual(result["sprite_count"], 2)
            first = Image.open(root / "out" / "demo" / "demo_sprite_001.png").convert("RGBA")
            self.assertEqual(first.getpixel((0, 0))[3], 255)
            self.assertEqual(first.size, (25, 25))

    def test_non_green_sheet_is_rejected_safely(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "plain.png"
            Image.new("RGB", (80, 80), "white").save(source)
            with self.assertRaises(ValueError):
                segment_sheet(source, root / "out", "demo", "ডেমো")


if __name__ == "__main__":
    unittest.main()
