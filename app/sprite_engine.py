from collections import deque
from pathlib import Path
import json
import re
import zipfile

from PIL import Image

MAX_IMAGE_PIXELS = 12_000_000
MIN_COMPONENT_AREA = 120
GREEN_THRESHOLD = 1.18


def _green_mask(image):
    rgba = image.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.load()
    mask = bytearray(width * height)
    green_count = 0
    for y in range(height):
        row = y * width
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a > 12 and g >= 90 and g > r * GREEN_THRESHOLD and g > b * 1.08:
                mask[row + x] = 1
                green_count += 1
    if green_count < width * height * 0.03:
        raise ValueError("সবুজ ব্যাকগ্রাউন্ড যথেষ্ট পাওয়া যায়নি; ভুল কাটিং এড়াতে এই শিট বাদ দেওয়া হয়েছে।")
    return rgba, mask


def _component_boxes(mask, width, height, min_area=MIN_COMPONENT_AREA):
    visited = bytearray(width * height)
    boxes = []
    for start in range(width * height):
        if not mask[start] or visited[start]:
            continue
        queue = deque([start])
        visited[start] = 1
        min_x = max_x = start % width
        min_y = max_y = start // width
        area = 0
        while queue:
            pos = queue.popleft()
            x, y = pos % width, pos // width
            area += 1
            min_x, max_x = min(min_x, x), max(max_x, x)
            min_y, max_y = min(min_y, y), max(max_y, y)
            for ny in range(max(0, y - 1), min(height, y + 2)):
                row = ny * width
                for nx in range(max(0, x - 1), min(width, x + 2)):
                    nxt = row + nx
                    if mask[nxt] and not visited[nxt]:
                        visited[nxt] = 1
                        queue.append(nxt)
        if area >= min_area and max_x - min_x >= 7 and max_y - min_y >= 7:
            boxes.append((min_x, min_y, max_x + 1, max_y + 1, area))
    boxes.sort(key=lambda b: (b[1], b[0]))
    return boxes


def segment_sheet(image_path, output_dir, character_id, display_name):
    source = Path(image_path)
    if not source.is_file():
        raise FileNotFoundError(f"রেফারেন্স শিট পাওয়া যায়নি: {source.name}")
    with Image.open(source) as opened:
        if opened.width * opened.height > MAX_IMAGE_PIXELS:
            raise ValueError("ছবিটি অনুমোদিত সর্বোচ্চ ১২ মেগাপিক্সেলের চেয়ে বড়।")
        original = opened.convert("RGBA")
    # Find connected components on a reduced analysis copy to keep memory and CPU bounded.
    scale = min(1.0, 800.0 / max(original.width, original.height))
    probe = original if scale == 1.0 else original.resize(
        (max(1, round(original.width * scale)), max(1, round(original.height * scale))),
        Image.Resampling.BILINEAR
    )
    _, green_mask = _green_mask(probe)
    foreground_mask = bytearray(probe.width * probe.height)
    probe_pixels = probe.load()
    for y in range(probe.height):
        row = y * probe.width
        for x in range(probe.width):
            r, g, b, a = probe_pixels[x, y]
            if a > 12 and not (g >= 90 and g > r * GREEN_THRESHOLD and g > b * 1.08):
                foreground_mask[row + x] = 1
    small_boxes = _component_boxes(foreground_mask, probe.width, probe.height, min_area=24)
    if not small_boxes:
        raise ValueError("আলাদা কোনো চরিত্রের অংশ পাওয়া যায়নি।")
    sx, sy = original.width / probe.width, original.height / probe.height
    boxes = []
    for left, top, right, bottom, area in small_boxes:
        boxes.append((
            max(0, int(left * sx)), max(0, int(top * sy)),
            min(original.width, int(right * sx + 0.999)),
            min(original.height, int(bottom * sy + 0.999)), area
        ))
    target = Path(output_dir) / character_id
    target.mkdir(parents=True, exist_ok=True)
    entries = []
    px = original.load()
    for index, (left, top, right, bottom, area) in enumerate(boxes, start=1):
        crop = original.crop((left, top, right, bottom))
        crop_px = crop.load()
        for y in range(top, bottom):
            for x in range(left, right):
                r, g, b, a = px[x, y]
                if a <= 12 or (g >= 90 and g > r * GREEN_THRESHOLD and g > b * 1.08):
                    crop_px[x-left, y-top] = (r, g, b, 0)
        filename = f"{character_id}_sprite_{index:03d}.png"
        destination = target / filename
        crop.save(destination, "PNG")
        entries.append({
            "sprite_id": f"{character_id}_{index:03d}",
            "file": str(destination.name),
            "url": f"/static/generated_sprites/{character_id}/{filename}",
            "bbox": {"left": left, "top": top, "right": right, "bottom": bottom},
            "foreground_pixels_estimate": area,
            "width": right-left,
            "height": bottom-top
        })
    return {
        "character_id": character_id,
        "display_name": display_name,
        "source_file": source.name,
        "sprite_count": len(entries),
        "sprites": entries,
        "note": "এটি character/pose foreground sprite। MP4 renderer এই artwork থেকেই পৃথক joint cutout layer তৈরি করে।"
    }

def build_sprite_library(characters, static_root):
    static_root = Path(static_root)
    output_root = static_root / "generated_sprites"
    output_root.mkdir(parents=True, exist_ok=True)
    results, errors = [], []
    for character in characters:
        sheet = character.get("sheet")
        if not sheet:
            continue
        source = static_root / "characters" / sheet
        try:
            results.append(segment_sheet(
                source, output_root, character["id"], character["name_bn"]
            ))
        except Exception as exc:
            errors.append({
                "character_id": character["id"],
                "display_name": character["name_bn"],
                "error": str(exc)
            })
    manifest = {
        "version": 1,
        "method": "green-screen connected-component pose extraction plus runtime joint-aware artwork cutouts",
        "rig_cutout_layers": "generated_from_each_selected_full_body_sprite_during_mp4_render",
        "identity_lock": True,
        "results": results,
        "errors": errors,
        "total_sprites": sum(item["sprite_count"] for item in results),
        "limitations": [
            "একসঙ্গে লেগে থাকা একাধিক অঙ্গ বা পোজ আলাদা করা যায় না।",
            "PNG sprite library-তে joint cutout layer আলাদা ফাইল হিসেবে export হয় না; MP4 rig renderer render-time-এ artwork থেকে এই layer তৈরি করে।",
            "রিগ renderer-এর bind pose হিসেবে প্রতিটি চরিত্রের শিটের সামনের দিকের প্রথম পূর্ণদেহের pose নির্বাচন করা হয়।"
        ]
    }
    manifest_path = output_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    zip_path = output_root / "sprite_library.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(manifest_path, "manifest.json")
        for item in results:
            folder = output_root / item["character_id"]
            for sprite in item["sprites"]:
                file_path = folder / sprite["file"]
                archive.write(file_path, f'{item["character_id"]}/{sprite["file"]}')
    manifest["download_url"] = "/api/sprites/download"
    manifest["manifest_url"] = "/api/sprites/manifest"
    return manifest
