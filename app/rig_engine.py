"""2D skeletal rig construction and forward-kinematics pose solver.

Coordinates are normalized to a 0..1 character canvas. The current proportions
are reference-sheet bind-pose coordinates; the renderer extracts artwork layers from the selected full-body sprite at render time.
"""
from __future__ import annotations

import copy
import math

POSES = {
    "neutral": {},
    "wave": {"left_upper_arm": -65, "left_forearm": -65},
    "wave_right": {"right_upper_arm": -65, "right_forearm": -65},
    "walk_left": {
        "left_thigh": -22, "left_shin": 28,
        "right_thigh": 22, "right_shin": -28,
        "left_upper_arm": 20, "left_forearm": -12,
        "right_upper_arm": -20, "right_forearm": 12,
    },
    "walk_right": {
        "left_thigh": 22, "left_shin": -28,
        "right_thigh": -22, "right_shin": 28,
        "left_upper_arm": -20, "left_forearm": 12,
        "right_upper_arm": 20, "right_forearm": -12,
    },
    "sit": {
        "left_thigh": -75, "right_thigh": -105,
        "left_shin": 95, "right_shin": 85,
        "left_upper_arm": 15, "right_upper_arm": -15,
    },
    "look_left": {"head": -12},
    "look_right": {"head": 12},
    "point": {"right_upper_arm": -95, "right_forearm": 30},
    "arms_open": {"left_upper_arm": 35, "right_upper_arm": -35,
                  "left_forearm": -20, "right_forearm": 20},
}

# Segment length in normalized canvas units; local angle is clockwise-positive
# in screen coordinates (positive Y points down).
BASE_BONES = [
    {"name":"torso", "parent":None, "part":"torso", "length":0.235, "angle":-90, "pivot":"hip_center", "limits":[-105,-75]},
    {"name":"neck", "parent":"torso", "part":"neck", "length":0.035, "angle":0, "pivot":"shoulder_center", "limits":[-35,35]},
    {"name":"head", "parent":"neck", "part":"head", "length":0.105, "angle":0, "pivot":"neck", "limits":[-25,25]},
    {"name":"left_upper_arm", "parent":"torso", "part":"left_upper_arm", "length":0.115, "angle":-120, "pivot":"left_shoulder", "limits":[-165,35]},
    {"name":"left_forearm", "parent":"left_upper_arm", "part":"left_forearm", "length":0.105, "angle":15, "pivot":"left_elbow", "limits":[-145,145]},
    {"name":"right_upper_arm", "parent":"torso", "part":"right_upper_arm", "length":0.115, "angle":120, "pivot":"right_shoulder", "limits":[-35,165]},
    {"name":"right_forearm", "parent":"right_upper_arm", "part":"right_forearm", "length":0.105, "angle":-15, "pivot":"right_elbow", "limits":[-145,145]},
    {"name":"left_thigh", "parent":None, "part":"left_thigh", "length":0.155, "angle":105, "pivot":"left_hip", "limits":[55,145]},
    {"name":"left_shin", "parent":"left_thigh", "part":"left_shin", "length":0.145, "angle":0, "pivot":"left_knee", "limits":[-5,155]},
    {"name":"left_foot", "parent":"left_shin", "part":"left_foot", "length":0.055, "angle":90, "pivot":"left_ankle", "limits":[45,135]},
    {"name":"right_thigh", "parent":None, "part":"right_thigh", "length":0.155, "angle":75, "pivot":"right_hip", "limits":[35,125]},
    {"name":"right_shin", "parent":"right_thigh", "part":"right_shin", "length":0.145, "angle":0, "pivot":"right_knee", "limits":[-5,155]},
    {"name":"right_foot", "parent":"right_shin", "part":"right_foot", "length":0.055, "angle":90, "pivot":"right_ankle", "limits":[45,135]},
]

def _clamp(value, low, high):
    return max(low, min(high, float(value)))


def solve_character_pose(rig: dict, pose_name: str = "neutral", overrides: dict | None = None) -> dict:
    if pose_name not in POSES:
        raise ValueError(f"অজানা পোজ: {pose_name}")
    bones = copy.deepcopy(rig.get("bones") or BASE_BONES)
    pose = dict(POSES[pose_name])
    if overrides:
        allowed = {bone["name"] for bone in bones}
        unknown = sorted(set(overrides) - allowed)
        if unknown:
            raise ValueError("অজানা জয়েন্ট/বোন: " + ", ".join(unknown))
        pose.update(overrides)

    root = rig.get("root", {"x":0.5, "y":0.62})
    points = {"hip_center":{"x":float(root["x"]), "y":float(root["y"])}}
    solved = {}
    pending = {bone["name"]:bone for bone in bones}
    while pending:
        progressed = False
        for name, bone in list(pending.items()):
            parent = bone.get("parent")
            if parent is not None and parent not in solved:
                continue
            if parent is None:
                start = points["hip_center"]
                parent_angle = 0.0
            else:
                start = solved[parent]["end"]
                parent_angle = solved[parent]["absolute_angle"]
            local = _clamp(bone["angle"] + pose.get(name, 0), *bone["limits"])
            # The root legs and torso use their authored screen-space angle.
            absolute = local if parent is None else parent_angle + local
            radians = math.radians(absolute)
            end = {
                "x": round(start["x"] + math.cos(radians)*bone["length"], 5),
                "y": round(start["y"] + math.sin(radians)*bone["length"], 5),
            }
            solved[name] = {
                "name":name, "part":bone["part"], "parent":parent,
                "start":start, "end":end,
                "local_angle":round(local,2), "absolute_angle":round(absolute,2),
                "length":bone["length"], "pivot":bone["pivot"],
            }
            pending.pop(name)
            progressed = True
        if not progressed:
            raise ValueError("রিগের parent সংযোগে চক্র বা অজানা parent আছে।")

    joints = {"hip_center":points["hip_center"]}
    for name, bone in solved.items():
        joints[bone["pivot"]] = bone["start"]
        joints[name + "_end"] = bone["end"]
    attachments = {
        "torso":{"x":0.5,"y":0.50,"rotation":solved["torso"]["absolute_angle"]+90},
        "head":{"x":solved["head"]["end"]["x"],"y":solved["head"]["end"]["y"],"rotation":solved["head"]["absolute_angle"]+90},
        "eyes":{"parent":"head","anchor":"face_center"},
        "mouth":{"parent":"head","anchor":"face_lower"},
        "hair":{"parent":"head","anchor":"hair_top"},
        "left_upper_arm":{"bone":"left_upper_arm"},
        "left_forearm":{"bone":"left_forearm"},
        "right_upper_arm":{"bone":"right_upper_arm"},
        "right_forearm":{"bone":"right_forearm"},
        "left_thigh":{"bone":"left_thigh"},
        "left_shin":{"bone":"left_shin"},
        "right_thigh":{"bone":"right_thigh"},
        "right_shin":{"bone":"right_shin"},
        "left_foot":{"bone":"left_foot"},
        "right_foot":{"bone":"right_foot"},
    }
    if rig.get("character_id") == "sharmin":
        attachments["braid"] = {"parent":"head","anchor":"braid_root"}
        attachments["dupatta"] = {"parent":"torso","anchor":"shoulder_drape"}
    return {
        "character_id":rig["character_id"], "display_name":rig["display_name"],
        "pose":pose_name, "coordinate_space":"normalized_0_to_1",
        "joints":joints, "bones":list(solved.values()), "attachments":attachments,
        "calibration_status":rig.get("calibration_status", "joint_attached_provisional_landmarks"),
        "render_ready":rig.get("calibration_status") == "reference_sheet_calibrated_front_bind_pose",
        "notice":("রেফারেন্স শিটের সামনের পূর্ণদেহের pose অনুযায়ী calibrated landmark ব্যবহার হচ্ছে।" if rig.get("calibration_status") == "reference_sheet_calibrated_front_bind_pose" else "এই চরিত্রের landmark reference sheet-এর front bind pose অনুযায়ী calibrated।")
    }


def validate_rig(rig: dict) -> dict:
    bones = rig.get("bones") or BASE_BONES
    names = [bone.get("name") for bone in bones]
    errors = []
    if len(names) != len(set(names)):
        errors.append("একই নামের একাধিক bone আছে।")
    name_set = set(names)
    for bone in bones:
        if bone.get("parent") is not None and bone["parent"] not in name_set:
            errors.append(f"{bone.get('name')}: parent পাওয়া যায়নি।")
        if not 0 < float(bone.get("length", 0)) <= 0.5:
            errors.append(f"{bone.get('name')}: bone length সীমার বাইরে।")
        if len(bone.get("limits", [])) != 2 or bone["limits"][0] > bone["limits"][1]:
            errors.append(f"{bone.get('name')}: angle limits ভুল।")
    try:
        neutral = solve_character_pose(rig, "neutral")
    except Exception as exc:
        errors.append(str(exc))
        neutral = None
    return {
        "character_id":rig.get("character_id"), "bone_count":len(bones),
        "joint_count":len(neutral["joints"]) if neutral else 0,
        "valid":not errors, "errors":errors,
        "calibration_status":rig.get("calibration_status", "joint_attached_provisional_landmarks"),
        "renderer_attached": bool(rig.get("landmarks"))
    }
