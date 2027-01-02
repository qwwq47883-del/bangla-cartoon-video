import io
import json
import unittest
import zipfile

from fastapi.testclient import TestClient

from app.main import app


class ApiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_reports_real_render_boundaries(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["render_capabilities"]["mp4"],
                         "joint_rigged_character_art_environment_and_captions")
        self.assertTrue(data["render_capabilities"]["character_art_animation"])
        self.assertTrue(data["render_capabilities"]["artwork_lip_sync"])
        self.assertFalse(data["render_capabilities"]["phoneme_accurate_lip_sync"])
        self.assertEqual(data["limits"]["video_seconds"], 300)

    def test_character_registry_is_available(self):
        response = self.client.get("/api/characters")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        ids = {item["id"] for item in data["main_characters"]}
        self.assertTrue({"yamin", "faisal", "sharmin"}.issubset(ids))

    def test_parse_and_plan_keep_known_speakers_and_scene_lines(self):
        story = "ইয়ামিন: আমি বাড়ি যাচ্ছি।\n\nফয়সাল মামা: বৃষ্টি শুরু হয়েছে।"
        parsed = self.client.post("/api/parse", json={"story": story})
        self.assertEqual(parsed.status_code, 200)
        self.assertEqual(parsed.json()["dialogues"][0]["voice_slot"], "yamin")
        planned = self.client.post("/api/plan", json={"story": story})
        self.assertEqual(planned.status_code, 200)
        data = planned.json()
        self.assertEqual(data["summary"]["scene_count"], 2)
        self.assertEqual(data["scenes"][0]["source_line_start"], 1)
        self.assertEqual(data["scenes"][1]["source_line_start"], 3)
        self.assertEqual(data["scenes"][1]["dialogue_count"], 1)

    def test_story_size_is_bounded(self):
        response = self.client.post("/api/plan", json={"story": "ক" * 120001})
        self.assertEqual(response.status_code, 422)

    def test_motion_plan_returns_scene_entries(self):
        response = self.client.post("/api/motion-plan",
                                    json={"story": "ইয়ামিন হাঁটতে লাগলো।"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["motion_plan"]["scenes"]), 1)

    def test_sitting_action_is_detected_for_video_pose(self):
        response = self.client.post("/api/plan",
                                    json={"story": "ইয়ামিন চেয়ারে বসে আছে।"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("sit", {action["code"] for action in response.json()["scenes"][0]["actions"]})

    def test_rig_status_and_pose_solver(self):
        status = self.client.get("/api/rigs/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(len(status.json()["rigs"]), 9)
        pose = self.client.post("/api/rigs/solve",
                                json={"character_id": "yamin", "pose": "neutral"})
        self.assertEqual(pose.status_code, 200)
        self.assertTrue(pose.json()["bones"])
        self.assertTrue(pose.json()["render_ready"])
        self.assertTrue(status.json()["rigs"][0]["renderer_attached"])
        self.assertTrue(status.json()["visual_review_required"])
        self.assertEqual(status.json()["total_rig_count"], 9)

    def test_real_character_art_preview_uses_attached_rig(self):
        response = self.client.get("/api/rigs/art-preview/yamin?pose=walk")
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.headers.get("content-type"), "image/png")
        self.assertTrue(response.content[:4] == bytes([137, 80, 78, 71]))

    def test_yamin_rig_parts_zip_contains_transparent_layers_and_quality_report(self):
        response = self.client.get("/api/rigs/parts/yamin.zip")
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.headers.get("content-type"), "application/zip")
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            names = set(archive.namelist())
            self.assertIn("head.png", names)
            self.assertIn("torso.png", names)
            self.assertIn("left_upper_arm.png", names)
            self.assertIn("parts_manifest.json", names)
            manifest = json.loads(archive.read("parts_manifest.json"))
            self.assertEqual(manifest["character_id"], "yamin")
            self.assertTrue(manifest["visual_review_required"])
            self.assertIn("head", manifest["part_stats"])
            self.assertIn("missing_or_empty_required_parts", manifest)

    def test_supporting_character_art_preview_has_bone_rig(self):
        response = self.client.get("/api/rigs/art-preview/khala?pose=gesture")
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.headers.get("content-type"), "image/png")

    def test_unknown_rig_is_not_found(self):
        response = self.client.post("/api/rigs/solve",
                                    json={"character_id": "not-a-character", "pose": "neutral"})
        self.assertEqual(response.status_code, 404)

    def test_animation_catalog_and_sample(self):
        catalog = self.client.get("/api/animation/catalog")
        self.assertEqual(catalog.status_code, 200)
        self.assertGreaterEqual(len(catalog.json()["actions"]), 19)
        sample = self.client.post("/api/animation/sample", json={
            "character_id": "yamin", "action": "walk", "elapsed_ms": 300
        })
        self.assertEqual(sample.status_code, 200)

    def test_environment_catalog_and_preview(self):
        catalog = self.client.get("/api/environment/catalog")
        self.assertEqual(catalog.status_code, 200)
        self.assertGreaterEqual(len(catalog.json()["effects"]), 11)
        preview = self.client.get("/api/environment/preview/rain")
        self.assertEqual(preview.status_code, 200)
        self.assertIn("<svg", preview.text)
        missing = self.client.get("/api/environment/preview/not-real")
        self.assertEqual(missing.status_code, 404)

    def test_speech_plan_has_emotion_and_lip_cues(self):
        response = self.client.post("/api/speech/plan",
                                    json={"story": "ইয়ামিন: আমি খুব খুশি!"})
        self.assertEqual(response.status_code, 200)
        segment = response.json()["segments"][0]
        self.assertEqual(segment["voice_slot"], "yamin")
        self.assertTrue(segment["lip_sync"])
        self.assertIn("emotion", segment)

    def test_invalid_audio_and_video_ids_are_rejected(self):
        audio = self.client.get("/api/speech/audio/not-an-id")
        video = self.client.get("/api/video/download/not-an-id")
        self.assertEqual(audio.status_code, 404)
        self.assertEqual(video.status_code, 404)

    def test_video_render_rejects_empty_story_and_bad_duration(self):
        empty = self.client.post("/api/video/render", json={"story": "   "})
        bad_duration = self.client.post("/api/video/render", json={
            "story": "ইয়ামিন বাড়ি গেল।", "duration_seconds": 301
        })
        self.assertEqual(empty.status_code, 422)
        self.assertEqual(bad_duration.status_code, 422)


if __name__ == "__main__":
    unittest.main()
