import json
import unittest
from pathlib import Path

from app.animation_engine import CLIPS, animation_catalog, sample_animation
from app.main import RIGS


class TimedAnimationTests(unittest.TestCase):
    def test_every_clip_samples_for_every_main_character(self):
        for rig in RIGS["rigs"]:
            for action in CLIPS:
                with self.subTest(character=rig["character_id"], action=action):
                    result = sample_animation(rig, action, 0)
                    self.assertEqual(result["action"], action)
                    self.assertEqual(len(result["pose_data"]["bones"]), 13)
                    self.assertFalse(result["render_ready"])

    def test_walk_loop_wraps_to_same_pose(self):
        rig = RIGS["rigs"][0]
        first = sample_animation(rig, "walk", 0)
        wrapped = sample_animation(rig, "walk", 1000)
        self.assertEqual(first["overrides"], wrapped["overrides"])
        self.assertEqual(first["root"], wrapped["root"])

    def test_non_looping_clip_clamps_at_end(self):
        rig = RIGS["rigs"][0]
        end = sample_animation(rig, "sit", 999999)
        clamped = sample_animation(rig, "sit", 720)
        self.assertEqual(end["progress"], 1)
        self.assertEqual(end["overrides"], clamped["overrides"])

    def test_intermediate_time_interpolates(self):
        rig = RIGS["rigs"][0]
        sample = sample_animation(rig, "gesture", 380)
        self.assertGreater(sample["progress"], 0)
        self.assertIn("right_upper_arm", sample["overrides"])

    def test_unknown_action_is_rejected(self):
        with self.assertRaises(ValueError):
            sample_animation(RIGS["rigs"][0], "fly", 100)

    def test_catalog_matches_clip_definitions(self):
        self.assertEqual({x["action"] for x in animation_catalog()}, set(CLIPS))


if __name__ == "__main__":
    unittest.main()
