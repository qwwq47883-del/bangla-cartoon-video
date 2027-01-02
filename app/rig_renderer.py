"""Joint-attached 2D cut-out rig renderer.

A character is split into transparent torso, head, upper/lower arms and legs
using normalized joint landmarks. Each part is rotated around its own joint,
then composited back in depth order. The landmarks are editable per character
in character_rigs.json; the default map is a safe starter calibration.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw

DEFAULT_LANDMARKS = {
    "head": [0.16, 0.02, 0.84, 0.34],
    "neck": [0.50, 0.32],
    "shoulder_center": [0.50, 0.34],
    "left_shoulder": [0.34, 0.34], "right_shoulder": [0.66, 0.34],
    "left_elbow": [0.23, 0.50], "right_elbow": [0.77, 0.50],
    "left_wrist": [0.15, 0.60], "right_wrist": [0.85, 0.60],
    "hip_center": [0.50, 0.70],
    "left_hip": [0.42, 0.70], "right_hip": [0.58, 0.70],
    "left_knee": [0.40, 0.83], "right_knee": [0.60, 0.83],
    "left_ankle": [0.38, 0.96], "right_ankle": [0.62, 0.96],
    "left_toe": [0.30, 0.98], "right_toe": [0.70, 0.98],
}
POSE_DELTAS = {
    "idle": {},
    "walk": {"left_upper_arm": 24, "right_upper_arm": -24,
             "left_forearm": -18, "right_forearm": 18,
             "left_thigh": -24, "right_thigh": 24,
             "left_shin": 32, "right_shin": -32},
    "run": {"left_upper_arm": 42, "right_upper_arm": -42,
            "left_forearm": -32, "right_forearm": 32,
            "left_thigh": -42, "right_thigh": 42,
            "left_shin": 48, "right_shin": -48},
    "sit": {"left_thigh": -62, "right_thigh": 62,
            "left_shin": 75, "right_shin": -75},
    "stand": {},
    "look": {"head": 10},
    "turn": {"head": 18, "torso": 5},
    "gesture": {"right_upper_arm": -65, "right_forearm": 25},
    "shout": {"right_upper_arm": -35, "left_upper_arm": 35},
    "happy": {"left_upper_arm": -55, "right_upper_arm": 55},
    "scared": {"left_upper_arm": -80, "right_upper_arm": 80},
    "surprised": {"left_upper_arm": -70, "right_upper_arm": 70},
    "play": {"left_upper_arm": -25, "right_upper_arm": 25},
    "action": {"right_upper_arm": -45, "right_forearm": 35},
    "laugh": {"head": -8},
    "cry": {"head": 12},
    "angry": {"left_upper_arm": -25, "right_upper_arm": 25},
    "whisper": {"head": 5, "torso": -4},
}

def _point(landmarks, name, size):
    x, y = landmarks[name]
    return (int(x * size[0]), int(y * size[1]))

def _masked_part(source, polygon, width):
    mask = Image.new("L", source.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.line(polygon, fill=255, width=max(3, int(width)), joint="curve")
    layer = Image.new("RGBA", source.size, (0, 0, 0, 0))
    layer.paste(source, (0, 0), mask)
    return layer

def _rotate_at(layer, pivot, degrees):
    if abs(degrees) < 0.01:
        return layer
    return layer.rotate(-degrees, resample=Image.Resampling.BICUBIC,
                        center=pivot, expand=False)

def rig_character_image(source: Image.Image, character_id: str,
                        action: str = "idle", phase: float = 0.0,
                        rig: dict | None = None) -> Image.Image:
    """Return a cut-out articulated frame with all parts attached at joints."""
    image = source.convert("RGBA")
    w, h = image.size
    landmarks = dict(DEFAULT_LANDMARKS)
    if rig and isinstance(rig.get("landmarks"), dict):
        landmarks.update(rig["landmarks"])
    delta = dict(POSE_DELTAS.get(action, {}))
    if action in ("walk", "run"):
        wave = math.sin(phase * (9.0 if action == "run" else 5.5))
        delta.update({
            "left_upper_arm": delta.get("left_upper_arm", 0) + 18 * wave,
            "right_upper_arm": delta.get("right_upper_arm", 0) - 18 * wave,
            "left_thigh": delta.get("left_thigh", 0) + 22 * wave,
            "right_thigh": delta.get("right_thigh", 0) - 22 * wave,
        })
    # Build parts from the original artwork; each part keeps its original pixels.
    shoulder_l = _point(landmarks, "left_shoulder", image.size)
    shoulder_r = _point(landmarks, "right_shoulder", image.size)
    elbow_l = _point(landmarks, "left_elbow", image.size)
    elbow_r = _point(landmarks, "right_elbow", image.size)
    wrist_l = _point(landmarks, "left_wrist", image.size)
    wrist_r = _point(landmarks, "right_wrist", image.size)
    hip_l = _point(landmarks, "left_hip", image.size)
    hip_r = _point(landmarks, "right_hip", image.size)
    knee_l = _point(landmarks, "left_knee", image.size)
    knee_r = _point(landmarks, "right_knee", image.size)
    ankle_l = _point(landmarks, "left_ankle", image.size)
    ankle_r = _point(landmarks, "right_ankle", image.size)
    head_box = landmarks["head"]
    head_mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(head_mask).ellipse((int(head_box[0]*w), int(head_box[1]*h),
                                      int(head_box[2]*w), int(head_box[3]*h)), fill=255)
    head = Image.new("RGBA", image.size, (0,0,0,0)); head.paste(image, (0,0), head_mask)
    torso_mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(torso_mask).polygon([
        _point(landmarks,"left_shoulder",image.size),
        (int(w*.42),int(h*.35)), (int(w*.58),int(h*.35)),
        _point(landmarks,"right_shoulder",image.size),
        _point(landmarks,"right_hip",image.size),
        _point(landmarks,"left_hip",image.size)
    ], fill=255)
    torso = Image.new("RGBA", image.size,(0,0,0,0)); torso.paste(image,(0,0),torso_mask)
    parts = [
        ("left_thigh", hip_l, knee_l, max(8,w*.15)),
        ("right_thigh", hip_r, knee_r, max(8,w*.15)),
        ("left_shin", knee_l, ankle_l, max(7,w*.12)),
        ("right_shin", knee_r, ankle_r, max(7,w*.12)),
        ("left_foot", ankle_l, _point(landmarks,"left_toe",image.size), max(6,w*.10)),
        ("right_foot", ankle_r, _point(landmarks,"right_toe",image.size), max(6,w*.10)),
        ("left_upper_arm", shoulder_l, elbow_l, max(7,w*.12)),
        ("right_upper_arm", shoulder_r, elbow_r, max(7,w*.12)),
        ("left_forearm", elbow_l, wrist_l, max(6,w*.10)),
        ("right_forearm", elbow_r, wrist_r, max(6,w*.10)),
    ]
    canvas = Image.new("RGBA", image.size, (0,0,0,0))
    # Rear limbs first, then torso, front limbs, and head.
    for name, start, end, thickness in parts[:6]:
        layer = _masked_part(image, [start,end], thickness)
        canvas.alpha_composite(_rotate_at(layer, start, delta.get(name,0)))
    canvas.alpha_composite(_rotate_at(
        torso, _point(landmarks, "hip_center", image.size), delta.get("torso", 0)
    ))
    for name, start, end, thickness in parts[6:]:
        layer = _masked_part(image, [start, end], thickness)
        canvas.alpha_composite(_rotate_at(layer, start, delta.get(name, 0)))
    # Palms are separate attached pieces at the wrist joints.
    for wrist_name in ("left_wrist", "right_wrist"):
        wx, wy = _point(landmarks, wrist_name, image.size)
        palm = Image.new("RGBA", image.size, (0, 0, 0, 0))
        palm_mask = Image.new("L", image.size, 0)
        radius = max(4, int(w * 0.055))
        ImageDraw.Draw(palm_mask).ellipse((wx-radius, wy-radius, wx+radius, wy+radius), fill=255)
        palm.paste(image, (0, 0), palm_mask)
        canvas.alpha_composite(palm)
    canvas.alpha_composite(_rotate_at(head, _point(landmarks, "neck", image.size),
                                      delta.get("head", 0)))
    return canvas

def load_character_rig(character_id: str) -> dict | None:
    """Load the character-specific skeleton and landmark attachment map."""
    config_path = Path(__file__).resolve().parent / "rigs" / "character_rigs.json"
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return next((rig for rig in data.get("rigs", [])
                 if rig.get("character_id") == character_id), None)
