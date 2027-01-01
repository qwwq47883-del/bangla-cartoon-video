import unittest

from app.main import StoryRequest, find_characters, find_character, parse_dialogues, plan_story


class StoryParserTests(unittest.TestCase):
    def test_bengali_spelling_aliases(self):
        self.assertEqual(find_character("ইয়ামিন ভাই").get("id"), "yamin")
        self.assertEqual(find_character("ফয়সাল মামা").get("id"), "faisal")
        self.assertEqual(find_character("শরমিন").get("id"), "sharmin")

    def test_multiple_characters_in_one_scene(self):
        found = find_characters("ইয়ামিন আর ফয়সাল মামা একসঙ্গে হাঁটতে লাগল")
        self.assertEqual(found, ["yamin", "faisal"])

    def test_dialogue_records_original_line_numbers(self):
        rows = parse_dialogues("ইয়ামিন: আসছি\n\nফয়সাল মামা: দাঁড়াও")
        self.assertEqual([row["source_line"] for row in rows], [1, 3])
        self.assertEqual([row["voice_slot"] for row in rows], ["yamin", "faisal"])

    def test_scene_dialogues_are_counted_once(self):
        story = (
            "ইয়ামিন: আমি যাচ্ছি।\n"
            "ইয়ামিন হাঁটতে লাগল।\n"
            "\n"
            "ফয়সাল মামা: দাঁড়াও!\n"
            "ফয়সাল মামা রেগে গেল।"
        )
        result = plan_story(StoryRequest(story=story))
        self.assertEqual(result["summary"]["scene_count"], 2)
        self.assertEqual([scene["dialogue_count"] for scene in result["scenes"]], [1, 1])
        self.assertEqual(
            [scene["characters"] for scene in result["scenes"]],
            [["yamin"], ["faisal"]],
        )
        self.assertEqual(
            [[action["code"] for action in scene["actions"]] for scene in result["scenes"]],
            [["walk"], ["angry"]],
        )

    def test_empty_story_returns_empty_plan(self):
        result = plan_story(StoryRequest(story="   "))
        self.assertEqual(result["summary"]["scene_count"], 0)
        self.assertEqual(result["dialogues"], [])


if __name__ == "__main__":
    unittest.main()
