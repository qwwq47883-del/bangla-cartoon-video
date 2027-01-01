import unittest

from app.environment_engine import EFFECTS, environment_catalog, render_environment
from app.main import StoryRequest, plan_story
from app.motion_engine import build_motion_plan


class EnvironmentAnimationTests(unittest.TestCase):
    def test_every_environment_effect_renders_valid_svg_shell(self):
        for code in EFFECTS:
            with self.subTest(effect=code):
                svg = render_environment(code)
                self.assertTrue(svg.startswith("<svg "))
                self.assertIn("</svg>", svg)
                self.assertIn("@keyframes", svg)

    def test_specific_effects_include_their_animated_elements(self):
        self.assertIn("env-rain", render_environment("rain"))
        self.assertIn("env-lightning", render_environment("storm"))
        self.assertIn("env-water", render_environment("water"))
        self.assertIn("env-bird", render_environment("birds"))
        self.assertIn("env-leaf", render_environment("trees"))
        self.assertIn("env-cow", render_environment("animals"))
        self.assertIn("env-fire", render_environment("fire"))

    def test_catalog_covers_all_effects(self):
        self.assertEqual({x["code"] for x in environment_catalog()}, set(EFFECTS))

    def test_story_environment_hints_map_to_preview_effects(self):
        cases = [
            ("বাইরে বৃষ্টি পড়ছে।", "rain"),
            ("আকাশে বিদ্যুৎ চমকাল।", "storm"),
            ("পুকুরের পানিতে ঢেউ উঠছে।", "water"),
            ("আকাশে পাখি উড়ছে।", "birds"),
            ("গাছের পাতা বাতাসে দুলছে।", "trees"),
            ("রাতে চাঁদ উঠেছে।", "night"),
            ("সকালে সূর্য উঠেছে।", "day"),
            ("বাজারে দোকান বসেছে।", "market"),
            ("ঘরের সামনে বাড়ি দেখা যায়।", "house"),
            ("আগুন জ্বলছে, ধোঁয়া উঠছে।", "fire"),
        ]
        for story, effect in cases:
            with self.subTest(effect=effect):
                planned = plan_story(StoryRequest(story=story))
                motion = build_motion_plan(planned["scenes"])
                self.assertTrue(any(x["effect"] == effect or
                                    (effect == "night" and x["effect"] == "night_sky") or
                                    (effect == "day" and x["effect"] == "daylight") or
                                    (effect == "market" and x["effect"] == "market_activity") or
                                    (effect == "house" and x["effect"] == "village_house")
                                    for x in motion["scenes"][0]["environment_motions"]))


if __name__ == "__main__":
    unittest.main()
