"""Render a downloadable MP4 storyboard/animatic from a Bengali story.

The current character rigs are not connected to the approved artwork yet. This
renderer therefore creates an animated environment-and-caption animatic rather
than claiming to produce fully articulated character animation.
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
from PIL import Image

from .environment_engine import EFFECTS, render_environment

WIDTH = 1280
HEIGHT = 720
FPS = 12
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
    lines = _wrap(caption, 50)[:3]
    caption_text = "".join(
        f'<text x="64" y="{HEIGHT-118+i*42}" font-size="30" fill="#ffffff" '
        f'font-family="Noto Sans Bengali, sans-serif">{html.escape(line)}</text>'
        for i, line in enumerate(lines)
    )
    names = " · ".join(characters[:4]) if characters else "গল্পের দৃশ্য"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}">
      <defs><linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#071526" stop-opacity=".48"/>
      <stop offset=".55" stop-color="#071526" stop-opacity="0"/>
      <stop offset="1" stop-color="#071526" stop-opacity=".88"/></linearGradient></defs>
      <rect width="1280" height="720" fill="url(#shade)"/>
      <rect x="28" y="26" width="180" height="46" rx="18" fill="#142c42" fill-opacity=".85"/>
      <text x="48" y="57" fill="white" font-size="23" font-family="sans-serif">দৃশ্য {scene_no}</text>
      <text x="1245" y="55" text-anchor="end" fill="white" font-size="19" font-family="Noto Sans Bengali, sans-serif">{html.escape(names)}</text>
      <rect x="34" y="565" width="1212" height="128" rx="18" fill="#081522" fill-opacity=".78"/>
      {caption_text}
      <rect x="34" y="700" width="1212" height="5" fill="#ffffff" fill-opacity=".25"/>
      <rect x="34" y="700" width="{max(0,min(1212,elapsed*1212)):.1f}" height="5" fill="#ffd45b"/>
    </svg>'''.encode("utf-8")


def build_video_manifest(scenes: list[dict], total_seconds: int | None = None) -> dict:
    if not scenes:
        raise ValueError("ভিডিও তৈরির মতো কোনো দৃশ্য পাওয়া যায়নি।")
    duration_weights = [max(1, len(str(s.get("narration", "")))) for s in scenes]
    total_weight = sum(duration_weights)
    seconds = max(8, min(MAX_VIDEO_SECONDS, int(total_seconds or max(12, total_weight // 18))))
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
            "source_line_start": scene.get("source_line_start"),
            "source_line_end": scene.get("source_line_end"),
        })
        cursor += duration
    return {
        "width": WIDTH, "height": HEIGHT, "fps": FPS,
        "duration_seconds": round(cursor, 3),
        "scene_count": len(rows), "scenes": rows,
        "render_type": "animated_environment_storyboard_animatic",
        "limitations": [
            "এই MP4-তে পরিবেশের অ্যানিমেশন ও গল্পের ক্যাপশন আছে।",
            "চরিত্রের আসল অঙ্গ-প্রত্যঙ্গের অ্যানিমেশন এখনো যুক্ত হয়নি।",
            "চরিত্রের আসল ছবিতে lip-sync cue বসানো এখনো যুক্ত হয়নি।"
        ]
    }


def render_story_video(scenes: list[dict], audio_path: str | None = None,
                       total_seconds: int | None = None) -> dict:
    manifest = build_video_manifest(scenes, total_seconds)
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    video_id = uuid.uuid4().hex
    silent_path = OUTPUT_ROOT / f"{video_id}_silent.mp4"
    final_path = OUTPUT_ROOT / f"{video_id}.mp4"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    with tempfile.TemporaryDirectory(prefix="bangla-cartoon-") as work:
        frame_pattern = str(Path(work) / "frame_%06d.png")
        frame_index = 0
        for scene in manifest["scenes"]:
            background_svg = render_environment(scene["environment"])
            background = Image.open(
                __import__("io").BytesIO(cairosvg.svg2png(
                    bytestring=background_svg.encode("utf-8"),
                    output_width=WIDTH, output_height=HEIGHT
                ))
            ).convert("RGB")
            overlay_svg = _svg_overlay(scene["scene_number"], scene["caption"],
                                       scene["characters"], 0.0)
            overlay = Image.open(
                __import__("io").BytesIO(cairosvg.svg2png(bytestring=overlay_svg))
            ).convert("RGBA")
            frame_count = max(1, round(scene["duration_seconds"] * FPS))
            for local_index in range(frame_count):
                # Slow 2% camera push gives the scene a gentle animated move.
                progress = local_index / max(1, frame_count - 1)
                scale = 1.0 + 0.02 * progress
                resized = background.resize((round(WIDTH*scale), round(HEIGHT*scale)), Image.Resampling.LANCZOS)
                left = (resized.width - WIDTH) // 2
                top = (resized.height - HEIGHT) // 2
                frame = resized.crop((left, top, left+WIDTH, top+HEIGHT)).convert("RGBA")
                frame.alpha_composite(overlay)
                frame.convert("RGB").save(frame_pattern % frame_index, "PNG", optimize=False)
                frame_index += 1

        silent_cmd = [
            ffmpeg, "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", frame_pattern, "-c:v", "libx264", "-preset", "ultrafast",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent_path)
        ]
        result = subprocess.run(silent_cmd, capture_output=True, text=True, timeout=240)
        if result.returncode != 0:
            raise RuntimeError("MP4 রেন্ডার ব্যর্থ: " + (result.stderr or "")[-700:])

    if audio_path:
        audio = Path(audio_path)
        if not audio.is_file():
            raise ValueError("নির্বাচিত অডিওটি সার্ভারে পাওয়া যায়নি। আবার অডিও তৈরি করুন।")
        mux_cmd = [
            ffmpeg, "-y", "-loglevel", "error", "-i", str(silent_path),
            "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-af", "apad", "-shortest", "-movflags", "+faststart", str(final_path)
        ]
        result = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=180)
        if result.returncode != 0:
            raise RuntimeError("অডিও-ভিডিও একত্র করা যায়নি: " + (result.stderr or "")[-700:])
        silent_path.unlink(missing_ok=True)
    else:
        silent_path.replace(final_path)

    return {
        "video_id": video_id,
        "download_url": f"/api/video/download/{video_id}",
        "file_name": "bangla_cartoon_story.mp4",
        "content_type": "video/mp4",
        "file_size_bytes": final_path.stat().st_size,
        **manifest,
        "audio_included": bool(audio_path),
    }
