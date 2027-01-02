"""Composite the installed identity-preserving pose sprites into video frames.

Each extracted sprite is a complete character pose from the supplied animation
sheet. The renderer switches between those poses for locomotion and overlays
small timed mouth shapes on the character artwork while its dialogue is active.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

from app.rig_renderer import rig_character_image, load_character_rig

CHARACTER_HEIGHT = 365
GROUND_Y = 500


@lru_cache(maxsize=256)
def _load_sprite(path_text: str) -> Image.Image:
    path = Path(path_text)
    with Image.open(path) as image:
        return image.convert("RGBA").copy()


def load_sprite_manifest(static_root: str | Path) -> dict:
    root = Path(static_root)
    manifest_path = root / "generated_sprites" / "manifest.json"
    if not manifest_path.is_file():
        return {}
    import json
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return {item["character_id"]: item.get("sprites", [])
                for item in data.get("results", [])}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _choose_pose(entries: list[dict], action: str, elapsed: float) -> dict:
    # Bind to the front-facing, top-left full-body pose in the approved sheet.
    # The old narrowest-aspect heuristic selected a side/profile view, which
    # made all normalized joint pivots visibly misalign.
    full_body = [item for item in entries
                 if float(item.get("height", 0)) >= 1.35 * max(1, float(item.get("width", 1)))]
    candidates = full_body or entries
    def sheet_position(item):
        box = item.get("bbox") or {}
        return (int(box.get("top", 10**9)), int(box.get("left", 10**9)))
    return min(candidates, key=sheet_position)

def _mouth(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
           shape: str, scale: float) -> None:
    left, top, right, bottom = box
    cx = (left + right) / 2
    cy = top + (bottom - top) * 0.292
    mw = max(5, int((right - left) * 0.075))
    mh = max(3, int((bottom - top) * (0.047 if shape in ("open", "round") else 0.022)))
    if shape == "closed":
        mh = max(2, int(mh * 0.55))
        draw.line((cx-mw/2, cy, cx+mw/2, cy), fill=(45, 20, 20, 255), width=max(2, mh))
    elif shape == "narrow":
        draw.ellipse((cx-mw*0.48, cy-mh*0.42, cx+mw*0.48, cy+mh*0.42),
                     fill=(55, 22, 24, 255))
    elif shape == "round":
        draw.ellipse((cx-mw*0.42, cy-mh*0.65, cx+mw*0.42, cy+mh*0.65),
                     fill=(42, 18, 22, 255))
        draw.ellipse((cx-mw*0.18, cy-mh*0.1, cx+mw*0.18, cy+mh*0.48),
                     fill=(205, 92, 105, 255))
    elif shape == "open":
        draw.ellipse((cx-mw*0.58, cy-mh*0.72, cx+mw*0.58, cy+mh*0.72),
                     fill=(38, 15, 20, 255))
        draw.ellipse((cx-mw*0.27, cy+mh*0.12, cx+mw*0.27, cy+mh*0.52),
                     fill=(210, 94, 111, 255))
    else:  # mid
        draw.ellipse((cx-mw*0.48, cy-mh*0.55, cx+mw*0.48, cy+mh*0.55),
                     fill=(48, 18, 22, 255))


def draw_character(frame: Image.Image, static_root: str | Path,
                   character_id: str, entries: list[dict], elapsed_seconds: float,
                   action: str = "idle", center_x: float = 0.5,
                   speaking_shape: str | None = None) -> bool:
    if not entries:
        return False
    root = Path(static_root)
    entry = _choose_pose(entries, action, elapsed_seconds)
    sprite_path = root / "generated_sprites" / character_id / entry["file"]
    if not sprite_path.is_file():
        return False
    sprite = _load_sprite(str(sprite_path))
    original_w, original_h = sprite.size
    if original_w < 2 or original_h < 2:
        return False
    height = CHARACTER_HEIGHT
    width = max(1, round(height * original_w / original_h))
    if width > 430:
        width = 430
        height = max(1, round(width * original_h / original_w))
    sprite = sprite.resize((width, height), Image.Resampling.LANCZOS)
    rig = load_character_rig(character_id)
    if rig is not None:
        sprite = rig_character_image(sprite, character_id, action, elapsed_seconds, rig)

    # Subtle body bounce plus scene-level travel for the walk/run cycle.
    phase = elapsed_seconds * (10.5 if action == "run" else 6.3)
    bounce = math.sin(phase) * (9 if action in ("walk", "run") else 2)
    travel = 0.0
    if action in ("walk", "run"):
        travel = math.sin(min(1.0, elapsed_seconds / 4.0) * math.pi / 2) * 150
    elif action == "look":
        travel = math.sin(elapsed_seconds * 1.8) * 3
    elif action == "turn":
        travel = math.sin(elapsed_seconds * 2.2) * 8
    x = int(frame.width * center_x - width / 2 + travel)
    y = int(GROUND_Y - height - bounce)
    # Draw the ground shadow directly on the existing frame. Creating a
    # transparent full-frame shadow for every character used several extra
    # megabytes per character per frame on small Render instances.
    ImageDraw.Draw(frame, "RGBA").ellipse(
        (x + width*0.18, GROUND_Y-8, x+width*0.82, GROUND_Y+8),
        fill=(20, 30, 25, 65)
    )
    frame.alpha_composite(sprite, (x, y))

    if speaking_shape:
        draw = ImageDraw.Draw(frame, "RGBA")
        _mouth(draw, (x, y, x+width, y+height), speaking_shape, 1.0)
    return True


def active_mouth_shape(segments: list[dict], character_id: str,
                       elapsed_ms: int) -> str | None:
    for segment in segments:
        if segment.get("visual_character") != character_id:
            continue
        if not (int(segment.get("start_ms", 0)) <= elapsed_ms <= int(segment.get("end_ms", 0))):
            continue
        for cue in segment.get("lip_sync", []):
            if int(cue.get("start_ms", 0)) <= elapsed_ms < int(cue.get("end_ms", 0)):
                return str(cue.get("mouth", "mid"))
        return "mid"
    return None
