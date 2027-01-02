import unittest

from app.main import StoryRequest, plan_story
from app.motion_engine import build_motion_plan


class MotionPlanIntegrationTests(unittest.TestCase):
    def test_story_actions_receive_real_timed_clip_keyframes(self):
        plan = plan_story(StoryRequest(story="ইয়ামিন হাঁটতে লাগল"))
        motion = build_motion_plan(plan["scenes"])
        self.assertEqual(len(motion["scenes"]), 1)
        walk = motion["scenes"][0]["character_motions"][0]
        self.assertEqual(walk["action"], "walk")
        self.assertEqual(walk["duration_ms"], 1000)
        self.assertEqual(len(walk["keyframes"]), 5)
        self.assertEqual(walk["sample_endpoint"], "/api/animation/sample")
        self.assertTrue(motion["scenes"][0]["render_ready"])


    def test_action_is_bound_to_the_named_actor(self):
        plan = plan_story(StoryRequest(story="ফয়সাল মামা দাঁড়িয়ে রইল।\nইয়ামিন দৌড়ে গেল।"))
        self.assertEqual(plan["scenes"][0]["actions"][0]["target_character"], "faisal")
        self.assertEqual(plan["scenes"][1]["actions"][0]["target_character"], "yamin")
        motion = build_motion_plan(plan["scenes"])
        self.assertTrue(motion["scenes"][1]["character_motions"][0]["render_ready"])

    def test_non_motion_scene_has_no_character_clip(self):
        plan = plan_story(StoryRequest(story="ইয়ামিন ঘরে ছিল।"))
        motion = build_motion_plan(plan["scenes"])
        self.assertEqual(motion["scenes"][0]["character_motions"], [])


if __name__ == "__main__":
    unittest.main()
