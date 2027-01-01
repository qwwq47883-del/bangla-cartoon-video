"""Time-based 2D character motion clips sampled onto the skeletal rig.

This stage animates the mathematical skeleton only. Artwork pivots and separate
transparent body-part sprites must be calibrated before character pixels move.
"""
from __future__ import annotations

import copy

try:
    from .rig_engine import solve_character_pose
except ImportError:
    from rig_engine import solve_character_pose

# Values are additive local bone-angle offsets (degrees) plus root translation
# in normalized canvas coordinates. Every clip starts and ends at a stable pose.
CLIPS = {
    "walk": {"duration_ms": 1000, "loop": True, "frames": [
        {"t": 0.00, "left_thigh": -24, "right_thigh": 24, "left_shin": 30, "right_shin": 0, "left_upper_arm": 24, "right_upper_arm": -24, "root_y": 0},
        {"t": 0.25, "left_thigh": 0, "right_thigh": 0, "left_shin": 12, "right_shin": 12, "left_upper_arm": 0, "right_upper_arm": 0, "root_y": -0.018},
        {"t": 0.50, "left_thigh": 24, "right_thigh": -24, "left_shin": 0, "right_shin": 30, "left_upper_arm": -24, "right_upper_arm": 24, "root_y": 0},
        {"t": 0.75, "left_thigh": 0, "right_thigh": 0, "left_shin": 12, "right_shin": 12, "left_upper_arm": 0, "right_upper_arm": 0, "root_y": -0.018},
        {"t": 1.00, "left_thigh": -24, "right_thigh": 24, "left_shin": 30, "right_shin": 0, "left_upper_arm": 24, "right_upper_arm": -24, "root_y": 0},
    ]},
    "run": {"duration_ms": 560, "loop": True, "frames": [
        {"t": 0, "left_thigh": -38, "right_thigh": 32, "left_shin": 48, "right_shin": 8, "left_upper_arm": 36, "right_upper_arm": -36, "root_y": -0.025},
        {"t": 0.25, "left_thigh": -8, "right_thigh": 8, "left_shin": 8, "right_shin": 8, "left_upper_arm": 10, "right_upper_arm": -10, "root_y": -0.055},
        {"t": 0.5, "left_thigh": 32, "right_thigh": -38, "left_shin": 8, "right_shin": 48, "left_upper_arm": -36, "right_upper_arm": 36, "root_y": -0.025},
        {"t": 0.75, "left_thigh": 8, "right_thigh": -8, "left_shin": 8, "right_shin": 8, "left_upper_arm": -10, "right_upper_arm": 10, "root_y": -0.055},
        {"t": 1, "left_thigh": -38, "right_thigh": 32, "left_shin": 48, "right_shin": 8, "left_upper_arm": 36, "right_upper_arm": -36, "root_y": -0.025},
    ]},
    "sit": {"duration_ms": 720, "loop": False, "frames": [
        {"t": 0}, {"t": 0.45, "left_thigh": -48, "right_thigh": -48, "left_shin": 65, "right_shin": 65, "left_upper_arm": 12, "right_upper_arm": -12, "root_y": 0.025},
        {"t": 1, "left_thigh": -72, "right_thigh": -72, "left_shin": 92, "right_shin": 92, "left_upper_arm": 12, "right_upper_arm": -12, "root_y": 0.045},
    ]},
    "stand": {"duration_ms": 680, "loop": False, "frames": [
        {"t": 0, "left_thigh": -72, "right_thigh": -72, "left_shin": 92, "right_shin": 92, "root_y": 0.045},
        {"t": 0.55, "left_thigh": -35, "right_thigh": -35, "left_shin": 45, "right_shin": 45, "root_y": 0.02},
        {"t": 1},
    ]},
    "look_left": {"duration_ms": 420, "loop": False, "frames": [{"t": 0}, {"t": 0.55, "head": -12}, {"t": 1, "head": -12}]},
    "look_right": {"duration_ms": 420, "loop": False, "frames": [{"t": 0}, {"t": 0.55, "head": 12}, {"t": 1, "head": 12}]},
    "turn": {"duration_ms": 650, "loop": False, "frames": [{"t": 0}, {"t": 0.5, "head": 18, "torso": -5}, {"t": 1, "head": 22, "torso": -8}]},
    "gesture": {"duration_ms": 760, "loop": False, "frames": [{"t": 0}, {"t": 0.35, "right_upper_arm": -55, "right_forearm": -25}, {"t": 0.72, "right_upper_arm": -72, "right_forearm": -15}, {"t": 1}]},
    "laugh": {"duration_ms": 820, "loop": True, "frames": [{"t": 0, "head": 2, "root_y": 0}, {"t": 0.25, "head": -5, "torso": -3, "root_y": -0.012}, {"t": 0.5, "head": 4, "torso": 2, "root_y": 0}, {"t": 0.75, "head": -5, "torso": -3, "root_y": -0.012}, {"t": 1, "head": 2, "root_y": 0}]},
    "cry": {"duration_ms": 1000, "loop": True, "frames": [{"t": 0, "head": 5, "left_upper_arm": 12, "right_upper_arm": -12}, {"t": 0.5, "head": 12, "left_upper_arm": 18, "right_upper_arm": -18, "root_y": 0.008}, {"t": 1, "head": 5, "left_upper_arm": 12, "right_upper_arm": -12}]},
    "shout": {"duration_ms": 540, "loop": False, "frames": [{"t": 0}, {"t": 0.3, "head": -8, "right_upper_arm": -48}, {"t": 0.75, "head": -8, "right_upper_arm": -48}, {"t": 1}]},
    "whisper": {"duration_ms": 820, "loop": False, "frames": [{"t": 0}, {"t": 0.4, "torso": 4, "head": -5, "right_upper_arm": -22}, {"t": 0.75, "torso": 4, "head": -5, "right_upper_arm": -22}, {"t": 1}]},
    "happy": {"duration_ms": 720, "loop": True, "frames": [{"t": 0, "root_y": 0}, {"t": 0.5, "left_upper_arm": -28, "right_upper_arm": 28, "root_y": -0.025}, {"t": 1, "root_y": 0}]},
    "angry": {"duration_ms": 700, "loop": False, "frames": [{"t": 0, "head": -4}, {"t": 0.45, "head": -7, "left_upper_arm": 24, "right_upper_arm": -24, "left_forearm": -18, "right_forearm": 18}, {"t": 0.8, "head": -4, "left_upper_arm": 18, "right_upper_arm": -18}, {"t": 1, "head": -4}]},
    "scared": {"duration_ms": 620, "loop": False, "frames": [{"t": 0}, {"t": 0.35, "head": 10, "left_upper_arm": -38, "right_upper_arm": 38, "root_y": -0.018}, {"t": 1, "head": 8, "left_upper_arm": -30, "right_upper_arm": 30}]},
    "surprised": {"duration_ms": 480, "loop": False, "frames": [{"t": 0}, {"t": 0.35, "head": -12, "left_upper_arm": -32, "right_upper_arm": 32, "root_y": -0.02}, {"t": 1, "head": -8, "left_upper_arm": -24, "right_upper_arm": 24}]},
    "sleep": {"duration_ms": 1600, "loop": True, "frames": [{"t": 0, "head": 3, "root_y": 0}, {"t": 0.5, "head": 3, "root_y": -0.006}, {"t": 1, "head": 3, "root_y": 0}]},
    "play": {"duration_ms": 900, "loop": True, "frames": [{"t": 0}, {"t": 0.35, "left_thigh": -20, "right_upper_arm": -42, "root_y": -0.02}, {"t": 0.7, "right_thigh": -20, "left_upper_arm": 42, "root_y": -0.01}, {"t": 1}]},
    "action": {"duration_ms": 680, "loop": False, "frames": [{"t": 0}, {"t": 0.45, "right_upper_arm": -62, "left_thigh": -18, "root_x": 0.025}, {"t": 1, "right_upper_arm": 12, "root_x": 0}]},
}

def _interpolate(a: dict, b: dict, amount: float) -> dict:
    keys = set(a) | set(b)
    keys.discard("t")
    return {key: float(a.get(key, 0.0)) + (float(b.get(key, 0.0)) - float(a.get(key, 0.0))) * amount for key in keys}

def sample_animation(rig: dict, action: str, elapsed_ms: float, loop: bool | None = None) -> dict:
    """Sample one clip at a timestamp and solve its current skeletal pose."""
    if action not in CLIPS:
        raise ValueError(f"অজানা অ্যানিমেশন: {action}")
    clip = CLIPS[action]
    duration = clip["duration_ms"]
    should_loop = clip["loop"] if loop is None else bool(loop)
    elapsed = max(0.0, float(elapsed_ms))
    if should_loop:
        elapsed = elapsed % duration
    else:
        elapsed = min(elapsed, duration)
    progress = elapsed / duration
    frames = clip["frames"]
    left, right = frames[0], frames[-1]
    for first, second in zip(frames, frames[1:]):
        if first["t"] <= progress <= second["t"]:
            left, right = first, second
            break
    span = right["t"] - left["t"]
    amount = 0.0 if span <= 0 else (progress - left["t"]) / span
    values = _interpolate(left, right, amount)
    overrides = {key: value for key, value in values.items() if key not in ("root_x", "root_y")}
    adjusted_rig = copy.deepcopy(rig)
    root = adjusted_rig.setdefault("root", {"x": 0.5, "y": 0.62})
    root["x"] = max(0.05, min(0.95, float(root["x"]) + values.get("root_x", 0.0)))
    root["y"] = max(0.05, min(0.95, float(root["y"]) + values.get("root_y", 0.0)))
    solved = solve_character_pose(adjusted_rig, "neutral", overrides)
    return {
        "action": action, "elapsed_ms": round(elapsed, 2),
        "duration_ms": duration, "progress": round(progress, 4),
        "loop": should_loop, "overrides": {k: round(v, 3) for k, v in overrides.items()},
        "root": root, "pose_data": solved, "render_ready": False,
        "notice": "এটি সময়ভিত্তিক কঙ্কাল অ্যানিমেশন প্রিভিউ; আসল চরিত্রের ছবির পিভট ও আলাদা অঙ্গ-স্প্রাইট এখনো যুক্ত হয়নি।"
    }

def animation_catalog() -> list[dict]:
    return [{"action": name, "duration_ms": clip["duration_ms"], "loop": clip["loop"],
             "keyframe_count": len(clip["frames"])} for name, clip in CLIPS.items()]
