import unittest

from app.main import RIGS
from app.rig_engine import POSES, solve_character_pose, validate_rig


class CharacterRigTests(unittest.TestCase):
    def test_every_main_character_has_valid_skeleton(self):
        for rig in RIGS["rigs"]:
            with self.subTest(character=rig["character_id"]):
                result = validate_rig(rig)
                self.assertTrue(result["valid"], result["errors"])
                self.assertEqual(result["bone_count"], 13)
                self.assertTrue(result["renderer_attached"], rig["character_id"])
                self.assertTrue(rig.get("landmarks"), rig["character_id"])
                self.assertGreaterEqual(result["joint_count"], 20)

    def test_neutral_pose_has_connected_bones_and_normalized_points(self):
        for rig in RIGS["rigs"]:
            pose = solve_character_pose(rig, "neutral")
            names = {bone["name"] for bone in pose["bones"]}
            self.assertEqual(len(names), 13)
            for bone in pose["bones"]:
                self.assertIn("x", bone["start"])
                self.assertIn("y", bone["start"])
                self.assertIn("x", bone["end"])
                self.assertIn("y", bone["end"])
                self.assertAlmostEqual(
                    ((bone["end"]["x"]-bone["start"]["x"])**2 +
                     (bone["end"]["y"]-bone["start"]["y"])**2)**0.5,
                    bone["length"], places=4
                )

    def test_pose_library_changes_joint_angles(self):
        rig = RIGS["rigs"][0]
        neutral = solve_character_pose(rig, "neutral")
        waving = solve_character_pose(rig, "wave")
        n = next(x for x in neutral["bones"] if x["name"] == "left_upper_arm")
        w = next(x for x in waving["bones"] if x["name"] == "left_upper_arm")
        self.assertNotEqual(n["absolute_angle"], w["absolute_angle"])

    def test_unknown_pose_or_bone_is_rejected(self):
        rig = RIGS["rigs"][0]
        with self.assertRaises(ValueError):
            solve_character_pose(rig, "flying")
        with self.assertRaises(ValueError):
            solve_character_pose(rig, "neutral", {"wing": 20})

    def test_sharmin_has_braid_and_dupatta_attachments(self):
        rig = next(x for x in RIGS["rigs"] if x["character_id"] == "sharmin")
        pose = solve_character_pose(rig, "neutral")
        self.assertIn("braid", pose["attachments"])
        self.assertIn("dupatta", pose["attachments"])


if __name__ == "__main__":
    unittest.main()
