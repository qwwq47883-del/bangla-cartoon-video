"""Render a Bengali story MP4 with cutout-rigged character artwork.

Registered pose sprites are segmented from approved character sheets. The
renderer extracts source pixels into approximate body-part layers and rotates
them around configured pivots. This is cutout animation, not mesh deformation;
mask boundaries and landmark alignment still require visual QA per character.
"""
from __future__ import annotations

import html
import json
import math
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

import cairosvg
import imageio_ffmpeg
from PIL import Image, ImageDraw

try:
    from .environment_engine import EFFECTS, render_environment
    from .character_renderer import load_sprite_manifest, draw_character, active_mouth_shape
except ImportError:
    from environment_engine import EFFECTS, render_environment
    from character_renderer import load_sprite_manifest, draw_character, active_mouth_shape

# Conservative defaults for Render's 512 MiB free instance.
# Keep the full 16:9 frame while reducing per-frame memory and encoder pressure.
WIDTH = 960
HEIGHT = 540
FPS = 8
MAX_VIDEO_SECONDS = 300
OUTPUT_ROOT = Path("/tmp/bangla-cartoon-renders")


def _wrap(text: str, limit: int = 46) -> list[str]:
    words = str(text or "").split()
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if len(candidate) > limit and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def _svg_overlay(scene_no: int, caption: str, characters: list[str], elapsed: float) -> bytes:
    lines = _wrap(caption, 46)[:3]
    caption_text = "".join(
        f'<text x="48" y="{HEIGHT-105+i*29}" font-size="24" fill="#ffffff" '
        f'font-family="Noto Sans Bengali, sans-serif">{html.escape(line)}</text>'
        for i, line in enumerate(lines)
    )
    names = " · ".join(characters[:4]) if characters else "গল্পের দৃশ্য"
    panel_y = HEIGHT - 135
    progress_y = HEIGHT - 6
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}">
      <defs><linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#071526" stop-opacity=".48"/>
      <stop offset=".55" stop-color="#071526" stop-opacity="0"/>
      <stop offset="1" stop-color="#071526" stop-opacity=".88"/></linearGradient></defs>
      <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#shade)"/>
      <rect x="20" y="20" width="150" height="38" rx="15" fill="#142c42" fill-opacity=".85"/>
      <text x="38" y="46" fill="white" font-size="19" font-family="sans-serif">দৃশ্য {scene_no}</text>
      <text x="{WIDTH-28}" y="44" text-anchor="end" fill="white" font-size="16" font-family="Noto Sans Bengali, sans-serif">{html.escape(names)}</text>
      <rect x="26" y="{panel_y}" width="{WIDTH-52}" height="112" rx="15" fill="#081522" fill-opacity=".78"/>
      {caption_text}
      <rect x="26" y="{progress_y}" width="{WIDTH-52}" height="4" fill="#ffffff" fill-opacity=".25"/>
      <rect x="26" y="{progress_y}" width="{max(0,min(WIDTH-52,elapsed*(WIDTH-52))):.1f}" height="4" fill="#ffd45b"/>
    </svg>'''.encode("utf-8")


def build_video_manifest(scenes: list[dict], total_seconds: int | None = None,
                         speech_segments: list[dict] | None = None) -> dict:
    if not scenes:
        raise ValueError("ভিডিও তৈরির মতো কোনো দৃশ্য পাওয়া যায়নি।")
    duration_weights = [max(1, len(str(s.get("narration", "")))) for s in scenes]
    total_weight = sum(duration_weights)
    seconds = max(8, min(MAX_VIDEO_SECONDS, int(total_seconds or max(12, total_weight // 18))))
    speech_segments = speech_segments or []
    lip_sync_character_ids = sorted({
        str(segment.get("visual_character"))
        for segment in speech_segments if segment.get("visual_character")
    })
    rows, cursor = [], 0.0
    for index, scene in enumerate(scenes):
        duration = seconds * duration_weights[index] / total_weight
        env = next((x.get("code") for x in scene.get("environment", []) if x.get("code") in EFFECTS), "day")
        rows.append({
            "scene_number": scene.get("scene_number", index + 1),
            "start_seconds": round(cursor, 3),
            "duration_seconds": round(duration, 3),
            "environment": env,
            "caption": str(scene.get("narration", "")),
            "characters": scene.get("characters", []),
            "actions": scene.get("actions", []),
            "source_line_start": scene.get("source_line_start"),
            "source_line_end": scene.get("source_line_end"),
        })
        cursor += duration
    return {
        "width": WIDTH, "height": HEIGHT, "fps": FPS,
        "duration_seconds": round(cursor, 3),
        "scene_count": len(rows), "scenes": rows,
        "render_type": "joint_rigged_character_art_environment_and_lip_sync",
        "character_art_animation": True,
        "artwork_lip_sync": bool(lip_sync_character_ids),
        "lip_sync_character_ids": lip_sync_character_ids,
        "speech_segment_count": len(speech_segments),
        "visual_review_required": True,
        "limitations": [
            "চরিত্রের মূল pose sprite থেকে source pixel বেছে অঙ্গের cutout layer তৈরি করে pivot ধরে ঘোরানো হয়; mask-এর সীমানা ও joint overlap প্রতিটি চরিত্রে চোখে দেখে যাচাই করতে হবে।",
            "এটি cutout rotation; পূর্ণ mesh deformation, perspective turn বা সব ধরনের complex pose সমর্থিত নয়।",
            "ভিডিও renderer-এর action set সীমিত; animation sample API-র সব keyframe clip সরাসরি MP4-তে প্রয়োগ হয় না।",
            "কথার সময় বাংলা অক্ষরভিত্তিক cue দিয়ে mouth-shape overlay বসে; এটি phoneme-accurate viseme alignment নয়।"
        ]
    }


def action_for_character(actions: list[dict], character_id: str,
                         first_character_id: str | None = None) -> str:
    """Choose only the motion assigned to this character, never broadcast it to all."""
    for motion in actions or []:
        target = motion.get("target_character")
        if target is None:
            target = first_character_id
        if target == character_id:
            return str(motion.get("code", "idle"))
    return "idle"


def render_story_video(scenes: list[dict], total_seconds: int | None = None,
                       speech_segments: list[dict] | None = None,
                       static_root: str | Path | None = None) -> dict:
    """Stream frames to ffmpeg with bounded memory for small Render instances."""
    speech_segments = speech_segments or []
    manifest = build_video_manifest(scenes, total_seconds, speech_segments)
    static_root = Path(static_root) if static_root else Path(__file__).resolve().parent / "static"
    sprite_library = load_sprite_manifest(static_root)
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    video_id = uuid.uuid4().hex
    silent_path = OUTPUT_ROOT / f"{video_id}_silent.mp4"
    final_path = OUTPUT_ROOT / f"{video_id}.mp4"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    silent_cmd = [
        ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "ultrafast",
        "-threads", "1", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(silent_path)
    ]
    process = subprocess.Popen(silent_cmd, stdin=subprocess.PIPE,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for scene in manifest["scenes"]:
            background_svg = render_environment(scene["environment"])
            background_png = cairosvg.svg2png(
                bytestring=background_svg.encode("utf-8"),
                output_width=WIDTH, output_height=HEIGHT
            )
            with Image.open(__import__("io").BytesIO(background_png)) as source:
                background = source.convert("RGB").copy()
            del background_png, background_svg

            overlay_svg = _svg_overlay(scene["scene_number"], scene["caption"],
                                       scene["characters"], 0.0)
            with Image.open(__import__("io").BytesIO(cairosvg.svg2png(
                    bytestring=overlay_svg))) as source:
                overlay = source.convert("RGBA").copy()
            del overlay_svg

            frame_count = max(1, round(scene["duration_seconds"] * FPS))
            effect = scene["environment"]
            character_ids = [cid for cid in scene.get("characters", [])
                             if cid in sprite_library and sprite_library[cid]]
            count = len(character_ids)
            actions = scene.get("actions", [])

            for local_index in range(frame_count):
                phase = local_index / FPS
                # Avoid allocating a second enlarged background for a tiny zoom.
                frame = background.copy().convert("RGBA")
                draw = ImageDraw.Draw(frame, "RGBA")
                if effect in ("rain", "storm"):
                    for drop in range(85):
                        x = (drop * 137 + int(phase * 190)) % WIDTH
                        y = (drop * 71 + int(phase * 330)) % HEIGHT
                        draw.line((x, y, x-12, y+28), fill=(205, 232, 255, 175), width=2)
                    if effect == "storm" and int(phase * 2.4) % 7 == 0:
                        draw.polygon([(660, 70), (638, 158), (670, 146),
                                      (644, 233), (705, 124), (678, 134)],
                                     fill=(255, 250, 190, 190))
                elif effect == "water":
                    for wave in range(9):
                        y = 382 + wave * 11
                        x = int((phase * 75 + wave * 95) % (WIDTH + 180)) - 90
                        draw.arc((x, y, x+150, y+30), 185, 350,
                                 fill=(205, 239, 255, 150), width=3)
                elif effect == "birds":
                    for bird in range(5):
                        x = int((bird * 195 + phase * 95) % (WIDTH + 100)) - 50
                        y = 98 + bird * 25 + int(math.sin(phase * 2 + bird) * 13)
                        draw.arc((x, y, x+22, y+16), 190, 330,
                                 fill=(35, 52, 68, 230), width=3)
                        draw.arc((x+18, y, x+40, y+16), 210, 350,
                                 fill=(35, 52, 68, 230), width=3)
                elif effect == "fire":
                    flicker = int(6 * math.sin(phase * 13))
                    draw.polygon([(WIDTH-135, HEIGHT-95), (WIDTH-112, HEIGHT-168-flicker),
                                  (WIDTH-90, HEIGHT-95)], fill=(255, 165, 42, 210))
                    draw.polygon([(WIDTH-124, HEIGHT-95), (WIDTH-112, HEIGHT-140+flicker),
                                  (WIDTH-101, HEIGHT-95)], fill=(255, 235, 105, 230))

                if count:
                    for char_index, character_id in enumerate(character_ids):
                        center = (char_index + 1) / (count + 1)
                        action = action_for_character(
                            actions, character_id,
                            first_character_id=character_ids[0]
                        )
                        absolute_ms = int((scene["start_seconds"] + phase) * 1000)
                        mouth_shape = active_mouth_shape(
                            speech_segments, character_id, absolute_ms
                        )
                        draw_character(
                            frame, static_root, character_id, sprite_library[character_id],
                            phase, action, center_x=center, speaking_shape=mouth_shape
                        )

                frame.alpha_composite(overlay)
                process.stdin.write(frame.convert("RGB").tobytes())
                del draw, frame

            del background, overlay

        process.stdin.close()
        stderr = process.stderr.read().decode("utf-8", "replace") if process.stderr else ""
        if process.stderr:
            process.stderr.close()
        return_code = process.wait(timeout=240)
        if return_code != 0:
            raise RuntimeError("MP4 রেন্ডার ব্যর্থ: " + stderr[-700:])
    except Exception:
        if process.poll() is None:
            process.kill()
            process.wait()
        if process.stdin and not process.stdin.closed:
            process.stdin.close()
        for temporary_path in (silent_path, final_path):
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise

    silent_path.replace(final_path)
    animated_character_ids = sorted({
        cid for scene in manifest["scenes"] for cid in scene.get("characters", [])
        if cid in sprite_library and sprite_library[cid]
    })
    visible_lip_sync_ids = sorted(
        set(animated_character_ids) & set(manifest.get("lip_sync_character_ids", []))
    )
    return {
        "video_id": video_id,
        "download_url": f"/api/video/download/{video_id}",
        "file_name": "bangla_cartoon_story.mp4",
        "content_type": "video/mp4",
        "file_size_bytes": final_path.stat().st_size,
        **manifest,
        "audio_included": False,
        "characters_animated": bool(animated_character_ids),
        "character_ids_animated": animated_character_ids,
        "artwork_lip_sync": bool(visible_lip_sync_ids),
        "lip_sync_character_ids": visible_lip_sync_ids,
    }
