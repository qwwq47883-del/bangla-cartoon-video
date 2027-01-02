"""Generate source-overlay, extracted-part, and action-pose QA sheets."""
from pathlib import Path
import json
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PIL import Image, ImageDraw, ImageFont, ImageChops
from app.main import ALL_CHARACTERS, ROOT, RIGS
from app.character_renderer import load_sprite_manifest, _choose_pose
from app.sprite_engine import build_sprite_library
from app.rig_renderer import extract_rig_parts, rig_character_image

OUT = ROOT.parent / "rig-visual-qa"
OUT.mkdir(parents=True, exist_ok=True)
STATIC = ROOT / "static"
build_sprite_library(ALL_CHARACTERS, STATIC)
library = load_sprite_manifest(STATIC)
rig_map = {r["character_id"]: r for r in RIGS.get("rigs", [])}
ACTIONS = ("walk", "run", "gesture", "point", "sit", "happy")
PALETTE = [
    (255, 70, 70, 115), (40, 160, 255, 115), (50, 205, 100, 115),
    (255, 180, 35, 115), (175, 90, 230, 115), (20, 210, 205, 115),
    (245, 90, 160, 115), (140, 180, 60, 115), (255, 120, 30, 115),
]

def checker(size, cell=12):
    im = Image.new("RGBA", size, (235, 235, 235, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, size[1], cell):
        for x in range(0, size[0], cell):
            if (x // cell + y // cell) % 2:
                d.rectangle((x, y, x+cell-1, y+cell-1), fill=(205,205,205,255))
    return im

def fit(im, box):
    im = im.copy()
    im.thumbnail(box, Image.Resampling.LANCZOS)
    return im

font = ImageFont.load_default()
summary = []
for character in ALL_CHARACTERS:
    cid = character["id"]
    entries = library.get(cid) or []
    if not entries:
        summary.append({"character_id": cid, "error": "No pose sprites"})
        continue
    entry = _choose_pose(entries, "idle", 0.0)
    source_path = STATIC / "generated_sprites" / cid / entry["file"]
    with Image.open(source_path) as opened:
        source = opened.convert("RGBA").copy()
    rig = rig_map.get(cid)
    parts = extract_rig_parts(source, rig)
    required = (rig or {}).get("parts_required", [])
    missing = [n for n in required if n not in parts or parts[n].getchannel("A").getbbox() is None]

    overlay = source.copy()
    for index, name in enumerate(required):
        layer = parts.get(name)
        if layer is None:
            continue
        alpha = layer.getchannel("A")
        tint = Image.new("RGBA", source.size, PALETTE[index % len(PALETTE)])
        tint.putalpha(ImageChops.multiply(alpha, tint.getchannel("A")))
        overlay.alpha_composite(tint)

    tile_w, tile_h, columns = 210, 270, 4
    rows = 2 + (len(required) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns*tile_w, rows*tile_h), (250,250,250,255))
    draw = ImageDraw.Draw(sheet)

    def paste_tile(im, col, row, label):
        x, y = col*tile_w, row*tile_h
        draw.text((x+8,y+6), label[:32], fill=(10,10,10,255), font=font)
        area = (x+8,y+26,tile_w-16,tile_h-36)
        bg = checker((area[2], area[3]))
        thumb = fit(im, (area[2], area[3]))
        bg.alpha_composite(thumb, ((bg.width-thumb.width)//2,(bg.height-thumb.height)//2))
        sheet.alpha_composite(bg, (area[0],area[1]))

    paste_tile(source,0,0,"SOURCE / "+cid)
    paste_tile(overlay,1,0,"PART MASK OVERLAY")
    paste_tile(rig_character_image(source,cid,"idle",rig=rig),2,0,"IDLE COMPOSITE")
    paste_tile(rig_character_image(source,cid,"walk",rig=rig),3,0,"WALK COMPOSITE")
    paste_tile(rig_character_image(source,cid,"run",rig=rig),0,1,"RUN COMPOSITE")
    paste_tile(rig_character_image(source,cid,"gesture",rig=rig),1,1,"GESTURE COMPOSITE")
    paste_tile(rig_character_image(source,cid,"point",rig=rig),2,1,"POINT COMPOSITE")
    paste_tile(rig_character_image(source,cid,"sit",rig=rig),3,1,"SIT COMPOSITE")
    for idx,name in enumerate(required):
        row = 2 + idx//columns
        col = idx%columns
        layer = parts.get(name, Image.new("RGBA",source.size,(0,0,0,0)))
        paste_tile(layer,col,row,name + (" [EMPTY]" if name in missing else ""))

    (OUT / f"{cid}_visual_qa.png").parent.mkdir(parents=True,exist_ok=True)
    sheet.convert("RGB").save(OUT / f"{cid}_visual_qa.png", quality=94)
    action_stats = {}
    for action in ACTIONS:
        rendered = rig_character_image(source,cid,action,rig=rig)
        action_stats[action] = {
            "changed_pixels": ImageChops.difference(source,rendered).convert("RGBA").getbbox() is not None,
            "alpha_bbox": rendered.getchannel("A").getbbox()
        }
    summary.append({
        "character_id":cid,"display_name":character.get("name_bn"),
        "source_sprite":entry["file"],"source_size":list(source.size),
        "required_parts":required,"empty_required_parts":missing,
        "part_pixel_counts":{n:sum(layer.getchannel("A").histogram()[1:]) for n,layer in parts.items()},
        "action_checks":action_stats
    })

(OUT / "qa_manifest.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({
    "characters":len(summary),
    "with_errors":sum(bool(x.get("error") or x.get("empty_required_parts")) for x in summary),
    "output":str(OUT)
},ensure_ascii=False))
