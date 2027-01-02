"""Motion timelines connected to the character cutout-sprite rig renderer."""
from __future__ import annotations

try:
    from .animation_engine import CLIPS
except ImportError:
    from animation_engine import CLIPS

try:
    from .rig_renderer import POSE_DELTAS, load_character_rig
except ImportError:
    from rig_renderer import POSE_DELTAS, load_character_rig

ACTION_MOTIONS = {
    "walk": {
        "duration_ms": 1200, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "walk_contact_left", "root_x": 0.00},
            {"t": 0.25, "pose": "walk_down_left", "root_x": 0.25},
            {"t": 0.50, "pose": "walk_contact_right", "root_x": 0.50},
            {"t": 0.75, "pose": "walk_down_right", "root_x": 0.75},
            {"t": 1, "pose": "walk_contact_left", "root_x": 1.00},
        ],
    },
    "run": {
        "duration_ms": 650, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "run_contact_left", "root_x": 0.00},
            {"t": 0.25, "pose": "run_air", "root_x": 0.30},
            {"t": 0.50, "pose": "run_contact_right", "root_x": 0.60},
            {"t": 0.75, "pose": "run_air", "root_x": 0.85},
            {"t": 1, "pose": "run_contact_left", "root_x": 1.00},
        ],
    },
    "sit": {
        "duration_ms": 700, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "standing"},
            {"t": 0.45, "pose": "knees_bending"},
            {"t": 1, "pose": "sitting"},
        ],
    },
    "stand": {
        "duration_ms": 650, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "sitting"},
            {"t": 0.5, "pose": "rising"},
            {"t": 1, "pose": "standing"},
        ],
    },
    "look": {
        "duration_ms": 500, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "face_forward"},
            {"t": 0.5, "pose": "look_side"},
            {"t": 1, "pose": "look_side_hold"},
        ],
    },
    "turn": {
        "duration_ms": 700, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "face_forward"},
            {"t": 0.5, "pose": "three_quarter_turn"},
            {"t": 1, "pose": "face_away_or_side"},
        ],
    },
    "gesture": {
        "duration_ms": 800, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "arms_rest"},
            {"t": 0.35, "pose": "arm_raise"},
            {"t": 0.7, "pose": "gesture_hold"},
            {"t": 1, "pose": "arms_rest"},
        ],
    },
    "laugh": {
        "duration_ms": 900, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "smile"},
            {"t": 0.25, "pose": "laugh_head_tilt"},
            {"t": 0.5, "pose": "laugh_open_mouth"},
            {"t": 0.75, "pose": "laugh_head_tilt"},
            {"t": 1, "pose": "smile"},
        ],
    },
    "cry": {
        "duration_ms": 1100, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "sad_face"},
            {"t": 0.5, "pose": "cry_head_down"},
            {"t": 1, "pose": "sad_face"},
        ],
    },
    "shout": {
        "duration_ms": 600, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "mouth_closed"},
            {"t": 0.3, "pose": "mouth_open_wide"},
            {"t": 0.7, "pose": "mouth_open_wide"},
            {"t": 1, "pose": "mouth_closed"},
        ],
    },
    "whisper": {
        "duration_ms": 900, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "neutral"},
            {"t": 0.35, "pose": "lean_forward_small"},
            {"t": 0.7, "pose": "whisper_mouth"},
            {"t": 1, "pose": "neutral"},
        ],
    },
    "happy": {
        "duration_ms": 800, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "smile"},
            {"t": 0.5, "pose": "happy_bounce"},
            {"t": 1, "pose": "smile"},
        ],
    },
    "angry": {
        "duration_ms": 800, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "angry_face"},
            {"t": 0.4, "pose": "fists_tense"},
            {"t": 0.8, "pose": "angry_gesture"},
            {"t": 1, "pose": "angry_face"},
        ],
    },
    "scared": {
        "duration_ms": 700, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "neutral"},
            {"t": 0.35, "pose": "startled"},
            {"t": 0.7, "pose": "lean_back"},
            {"t": 1, "pose": "scared_hold"},
        ],
    },
    "surprised": {
        "duration_ms": 550, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "neutral"},
            {"t": 0.4, "pose": "surprised_face"},
            {"t": 1, "pose": "surprised_hold"},
        ],
    },
    "sleep": {
        "duration_ms": 1800, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "eyes_closed"},
            {"t": 0.5, "pose": "sleep_breath_in"},
            {"t": 1, "pose": "sleep_breath_out"},
        ],
    },
    "play": {
        "duration_ms": 1000, "loop": True,
        "keyframes": [
            {"t": 0, "pose": "play_ready"},
            {"t": 0.35, "pose": "play_action_a"},
            {"t": 0.7, "pose": "play_action_b"},
            {"t": 1, "pose": "play_ready"},
        ],
    },
    "action": {
        "duration_ms": 750, "loop": False,
        "keyframes": [
            {"t": 0, "pose": "action_ready"},
            {"t": 0.45, "pose": "action_motion"},
            {"t": 1, "pose": "action_finish"},
        ],
    },
}

ENVIRONMENT_MOTIONS = {
    "rain": {"loop": True, "duration_ms": 900, "effect": "rain_particles"},
    "storm": {"loop": True, "duration_ms": 1400, "effect": "storm_flash_and_cloud"},
    "water": {"loop": True, "duration_ms": 1800, "effect": "water_ripples"},
    "birds": {"loop": True, "duration_ms": 1200, "effect": "bird_flight"},
    "animals": {"loop": True, "duration_ms": 1300, "effect": "animal_idle_or_walk"},
    "trees": {"loop": True, "duration_ms": 2200, "effect": "tree_sway"},
    "fire": {"loop": True, "duration_ms": 700, "effect": "fire_and_smoke"},
    "night": {"loop": True, "duration_ms": 16000, "effect": "night_sky"},
    "day": {"loop": True, "duration_ms": 12000, "effect": "daylight"},
    "market": {"loop": True, "duration_ms": 6000, "effect": "market_activity"},
    "house": {"loop": True, "duration_ms": 8000, "effect": "village_house"},
    "school": {"loop": True, "duration_ms": 8000, "effect": "schoolyard_activity"},
    "field": {"loop": True, "duration_ms": 9000, "effect": "field_wind"},
    "road": {"loop": True, "duration_ms": 7000, "effect": "roadside_activity"},
    "kitchen": {"loop": True, "duration_ms": 8000, "effect": "kitchen_smoke"},
    "shop": {"loop": True, "duration_ms": 7000, "effect": "shop_activity"},
    "forest": {"loop": True, "duration_ms": 10000, "effect": "forest_leaves"},
    "courtyard": {"loop": True, "duration_ms": 8000, "effect": "courtyard_breeze"},
    "farm": {"loop": True, "duration_ms": 9000, "effect": "crop_sway"},
    "bridge": {"loop": True, "duration_ms": 9000, "effect": "bridge_water_ripples"},
}

def build_motion_plan(scenes: list[dict]) -> dict:
    planned_scenes = []
    for scene in scenes:
        motions = []
        for action in scene.get("actions", []):
            code = action.get("code")
            profile = ACTION_MOTIONS.get(code)
            if profile:
                clip = CLIPS.get(code)
                target_character = action.get("target_character") or next(iter(scene.get("characters") or []), None)
                rig = load_character_rig(target_character) if target_character else None
                renderer_attached = bool(
                    rig and rig.get("landmarks")
                    and rig.get("calibration_status") == "reference_sheet_calibrated_front_bind_pose"
                )
                # The renderer keeps covered lower-body artwork as a single source-pixel layer.
                # Do not claim a seated pose is rendered when the character has no separable legs.
                lower_body_static = bool(rig and rig.get("static_lower_body"))
                renderer_action = code if code in POSE_DELTAS else None
                action_has_visible_rig_motion = bool(renderer_action and not (lower_body_static and code == "sit"))
                render_ready = bool(renderer_attached and action_has_visible_rig_motion)
                motions.append({
                    "action": code,
                    "renderer_action": renderer_action,
                    "label_bn": action.get("label_bn", code),
                    "target_character": target_character,
                    "rig_attached": renderer_attached,
                    "render_ready": render_ready,
                    "render_limitation": ("রেফারেন্স পোশাকে পা ঢাকা থাকায় বসার পূর্ণ পোজ তৈরি করা যাচ্ছে না।" if lower_body_static and code == "sit" else None),
                    **profile,
                    **({
                        "duration_ms": clip["duration_ms"],
                        "loop": clip["loop"],
                        "keyframes": clip["frames"],
                        "sample_endpoint": "/api/animation/sample",
                    } if clip else {}),
                })
        environment = []
        for item in scene.get("environment", []):
            profile = ENVIRONMENT_MOTIONS.get(item.get("code"))
            if profile:
                environment.append({
                    "effect": profile["effect"],
                    "preview_code": item.get("code"),
                    "preview_endpoint": "/api/environment/preview/" + str(item.get("code")),
                    "label_bn": item.get("label_bn", item.get("code")),
                    "loop": profile["loop"],
                    "duration_ms": profile["duration_ms"],
                })
        planned_scenes.append({
            "scene_number": scene.get("scene_number"),
            "character_motions": motions,
            "environment_motions": environment,
            "requires_sprite_rig": bool(motions),
            "render_ready": all(item["render_ready"] for item in motions) if motions else True,
        })
    return {
        "version": 1,
        "coordinate_system": "normalized_0_to_1",
        "scenes": planned_scenes,
        "notice": "মুভমেন্টের render-ready অবস্থা প্রকৃত cutout-rig সংযোগ ও দৃশ্যমান অঙ্গের সক্ষমতা যাচাই করে দেখানো হয়; ঢাকা অঙ্গের অসমর্থিত পোজকে সমর্থিত বলা হয় না।",
    }
