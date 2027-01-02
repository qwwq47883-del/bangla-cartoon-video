"""Pixel-preserving cut-out character rig renderer.

Every limb is extracted into its own RGBA layer with deliberately extended
joint caps. The overlap is intentional: it hides the original cut edge during
rotation and prevents transparent holes at shoulders, elbows, hips and knees.
Landmarks are calibrated per character from the front-facing full-body pose in its
approved reference sheet. Each source sprite must be that same front bind pose.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops

POSE_DELTAS = {
    "idle": {}, "stand": {},
    "walk": {"left_upper_arm": 22, "right_upper_arm": -22,
             "left_forearm": -16, "right_forearm": 16,
             "left_thigh": -25, "right_thigh": 25,
             "left_shin": 30, "right_shin": -30},
    "run": {"left_upper_arm": 40, "right_upper_arm": -40,
            "left_forearm": -30, "right_forearm": 30,
            "left_thigh": -42, "right_thigh": 42,
            "left_shin": 48, "right_shin": -48},
    "sit": {"left_thigh": -55, "right_thigh": 55,
            "left_shin": 65, "right_shin": -65},
    "look": {"head": 10}, "look_left": {"head": -10},
    "look_right": {"head": 10}, "turn": {"head": 16, "torso": 4},
    "gesture": {"right_upper_arm": -62, "right_forearm": 22},
    "point": {"right_upper_arm": -72, "right_forearm": 18},
    "shout": {"right_upper_arm": -35, "left_upper_arm": 35},
    "happy": {"left_upper_arm": -50, "right_upper_arm": 50},
    "scared": {"left_upper_arm": -72, "right_upper_arm": 72},
    "surprised": {"left_upper_arm": -65, "right_upper_arm": 65},
    "laugh": {"head": -7}, "cry": {"head": 9},
    "angry": {"left_upper_arm": -22, "right_upper_arm": 22},
    "whisper": {"head": 4, "torso": -3},
}

DEFAULT_LANDMARKS = {
    "head": [0.16, 0.02, 0.84, 0.34],
    "neck": [0.50, 0.32], "shoulder_center": [0.50, 0.36],
    "left_shoulder": [0.34, 0.36], "right_shoulder": [0.66, 0.36],
    "left_elbow": [0.23, 0.50], "right_elbow": [0.77, 0.50],
    "left_wrist": [0.15, 0.60], "right_wrist": [0.85, 0.60],
    "hip_center": [0.50, 0.70],
    "left_hip": [0.42, 0.70], "right_hip": [0.58, 0.70],
    "left_knee": [0.40, 0.83], "right_knee": [0.60, 0.83],
    "left_ankle": [0.38, 0.96], "right_ankle": [0.62, 0.96],
    "left_toe": [0.30, 0.98], "right_toe": [0.70, 0.98],
}

def _pt(lm, name, size):
    x, y = lm[name]
    return (round(float(x)*size[0]), round(float(y)*size[1]))

def _capsule_mask(size, a, b, radius, extend_start=0.0, extend_end=0.0):
    ax, ay = a; bx, by = b
    dx, dy = bx-ax, by-ay
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx/length, dy/length
    a2 = (round(ax-ux*extend_start), round(ay-uy*extend_start))
    b2 = (round(bx+ux*extend_end), round(by+uy*extend_end))
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    width = max(2, round(radius*2))
    d.line((a2, b2), fill=255, width=width)
    for x, y in (a2, b2):
        d.ellipse((x-radius, y-radius, x+radius, y+radius), fill=255)
    return mask

def _extract(source, mask):
    # Feather only the alpha edge by one pixel; retain the source artwork RGB.
    mask = mask.filter(ImageFilter.GaussianBlur(0.35))
    layer = source.copy()
    layer.putalpha(Image.composite(source.getchannel("A"), Image.new("L", source.size, 0), mask))
    return layer

def _rotate(layer, pivot, angle):
    if abs(angle) < 0.001:
        return layer
    return layer.rotate(-angle, resample=Image.Resampling.BICUBIC,
                        center=pivot, expand=False)


_PART_PIVOTS = {
    "torso": "hip_center", "head": "neck",
    "left_upper_arm": "left_shoulder", "left_forearm": "left_elbow",
    "right_upper_arm": "right_shoulder", "right_forearm": "right_elbow",
    "left_thigh": "left_hip", "left_shin": "left_knee", "left_foot": "left_ankle",
    "right_thigh": "right_hip", "right_shin": "right_knee", "right_foot": "right_ankle",
}


def _rotate_chain(layer, part, lm, size, deltas):
    """Compose local and ancestor rotations, then resample the sprite once."""
    chains = {
        "torso": ("torso",),
        "head": ("head", "torso"),
        "left_upper_arm": ("left_upper_arm", "torso"),
        "left_forearm": ("left_forearm", "left_upper_arm", "torso"),
        "right_upper_arm": ("right_upper_arm", "torso"),
        "right_forearm": ("right_forearm", "right_upper_arm", "torso"),
        "left_thigh": ("left_thigh",),
        "left_shin": ("left_shin", "left_thigh"),
        "left_foot": ("left_foot", "left_shin", "left_thigh"),
        "right_thigh": ("right_thigh",),
        "right_shin": ("right_shin", "right_thigh"),
        "right_foot": ("right_foot", "right_shin", "right_thigh"),
    }
    # Forward affine transform, initially identity. Each ancestor is
    # multiplied on the left so the child pivot follows its parent.
    matrix = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
    changed = False
    for bone_name in chains.get(part, (part,)):
        pivot_name = _PART_PIVOTS.get(bone_name)
        angle = float(deltas.get(bone_name, 0))
        if not pivot_name or abs(angle) < 0.001:
            continue
        px, py = _pt(lm, pivot_name, size)
        radians = math.radians(angle)
        cosine, sine = math.cos(radians), math.sin(radians)
        rotation = (
            cosine, -sine, px - cosine*px + sine*py,
            sine, cosine, py - sine*px - cosine*py,
        )
        a, b, c, d, e, f = matrix
        ra, rb, rc, rd, re, rf = rotation
        matrix = (
            ra*a + rb*d, ra*b + rb*e, ra*c + rb*f + rc,
            rd*a + re*d, rd*b + re*e, rd*c + re*f + rf,
        )
        changed = True
    if not changed:
        return layer
    a, b, c, d, e, f = matrix
    determinant = a*e - b*d
    inverse = (
        e/determinant, -b/determinant, (b*f - e*c)/determinant,
        -d/determinant, a/determinant, (d*c - a*f)/determinant,
    )
    return layer.transform(
        layer.size, Image.Transform.AFFINE, inverse,
        resample=Image.Resampling.BICUBIC,
    )

def _segment_specs(lm, size):
    w, h = size
    # Radius and end overlaps are scaled to the actual sprite, not fixed pixels.
    specs = []
    for part in ("thigh", "shin", "foot"):
        for side in ("left", "right"):
            start = {"thigh":"hip", "shin":"knee", "foot":"ankle"}[part]
            end = {"thigh":"knee", "shin":"ankle", "foot":"toe"}[part]
            radius = {"thigh":w*.075, "shin":w*.060, "foot":w*.045}[part]
            specs.append((side+"_"+part, side+"_"+start, side+"_"+end,
                          max(3,radius), w*.035, w*.030))
    for part in ("upper_arm", "forearm"):
        for side in ("left", "right"):
            start = "shoulder" if part=="upper_arm" else "elbow"
            end = "elbow" if part=="upper_arm" else "wrist"
            radius = w*.060 if part=="upper_arm" else w*.050
            specs.append((side+"_"+part, side+"_"+start, side+"_"+end,
                          max(3,radius), w*.035, w*.030))
    return [(n,_pt(lm,a,size),_pt(lm,b,size),r,es,ee) for n,a,b,r,es,ee in specs]


def _normalised_polygon_mask(size, points, expand=0):
    """Build an antialiased polygon mask in normalized full-sprite coordinates."""
    w, h = size
    scale = 3
    mask = Image.new("L", (w*scale, h*scale), 0)
    polygon = [(round(x*w*scale), round(y*h*scale)) for x, y in points]
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    if expand:
        mask = mask.filter(ImageFilter.MaxFilter(expand*2*scale+1))
    return mask.resize(size, Image.Resampling.LANCZOS)


def _yamin_cutout_masks(size):
    """Normalized region masks for Yamin's front-facing bind pose.

    Adjacent masks deliberately overlap at joints. These masks only select pixels
    from the supplied sprite; they never synthesize missing body artwork.
    """
    shapes = {
        "head": [
            (.18,.04),(.25,.015),(.39,.005),(.58,.005),(.74,.025),(.83,.075),
            (.87,.17),(.84,.27),(.78,.32),(.69,.35),(.60,.365),(.40,.365),
            (.30,.35),(.21,.31),(.15,.25),(.13,.16)
        ],
        "hair": [
            (.18,.20),(.14,.16),(.15,.09),(.23,.035),(.36,.005),(.60,.005),
            (.76,.035),(.85,.10),(.87,.19),(.83,.27),(.77,.29),(.73,.22),
            (.66,.24),(.58,.22),(.48,.235),(.39,.22),(.31,.24),(.24,.22)
        ],
        "neck": [(.40,.32),(.60,.32),(.61,.39),(.57,.415),(.43,.415),(.39,.39)],
        "torso": [
            (.37,.355),(.63,.355),(.73,.385),(.77,.61),(.75,.655),
            (.67,.67),(.33,.67),(.25,.655),(.23,.61),(.27,.385)
        ],
        "left_upper_arm": [
            (.25,.365),(.30,.375),(.29,.45),(.27,.55),(.25,.635),
            (.22,.675),(.18,.665),(.17,.625),(.19,.53),(.20,.44)
        ],
        "left_forearm": [
            (.19,.515),(.24,.535),(.23,.625),(.22,.675),(.20,.705),
            (.17,.715),(.14,.695),(.135,.665),(.15,.625),(.16,.57)
        ],
        "right_upper_arm": [
            (.75,.365),(.70,.375),(.71,.45),(.73,.55),(.75,.635),
            (.78,.675),(.82,.665),(.83,.625),(.81,.53),(.80,.44)
        ],
        "right_forearm": [
            (.81,.515),(.76,.535),(.77,.625),(.78,.675),(.80,.705),
            (.83,.715),(.86,.695),(.865,.665),(.85,.625),(.84,.57)
        ],
        "left_thigh": [
            (.27,.635),(.49,.635),(.49,.765),(.47,.79),(.29,.785),(.25,.76)
        ],
        "right_thigh": [
            (.51,.635),(.73,.635),(.75,.76),(.71,.785),(.53,.79),(.51,.765)
        ],
        "left_shin": [
            (.29,.765),(.46,.77),(.46,.925),(.43,.955),(.34,.96),(.28,.93)
        ],
        "right_shin": [
            (.54,.77),(.71,.765),(.72,.93),(.66,.96),(.57,.955),(.54,.925)
        ],
        "left_foot": [
            (.34,.91),(.44,.91),(.47,.95),(.50,.975),(.48,.99),
            (.35,.995),(.28,.985),(.26,.965),(.29,.94)
        ],
        "right_foot": [
            (.56,.91),(.66,.91),(.71,.94),(.74,.965),(.72,.985),
            (.65,.995),(.52,.99),(.50,.975),(.53,.95)
        ],
        "eyes": [(.34,.19),(.66,.19),(.66,.265),(.34,.265)],
        "mouth": [(.44,.27),(.56,.27),(.56,.315),(.44,.315)],
    }
    return {name: _normalised_polygon_mask(size, points, expand=1)
            for name, points in shapes.items()}

def extract_rig_parts(source: Image.Image, rig: dict | None = None) -> dict[str, Image.Image]:
    """Return named transparent cutout layers, preserving source artwork pixels.

    Yamin uses reference-sheet traced polygons. Other registered characters retain
    the calibrated joint-mask fallback until their own part outlines are traced.
    """
    image = source.convert("RGBA")
    if rig and rig.get("character_id") == "yamin":
        w, h = image.size
        masks = _yamin_cutout_masks(image.size)
        # A polygon can miss a simplified sprite or a differently cropped pose.
        # Widen the selection around the calibrated joint, but preserve source
        # alpha: if the source has no pixels there, the resulting layer stays empty.
        lm = dict(DEFAULT_LANDMARKS)
        if isinstance(rig.get("landmarks"), dict):
            lm.update(rig["landmarks"])
        for name, a, b, radius, extend_start, extend_end in _segment_specs(lm, image.size):
            layer = _extract(image, masks[name])
            if layer.getchannel("A").getbbox() is None:
                # Use a wider calibrated joint corridor for compact sprites and
                # synthetic previews whose limb widths differ from the master sheet.
                fallback = _capsule_mask(
                    image.size, a, b, max(radius, w * 0.13),
                    max(extend_start, w * 0.05), max(extend_end, w * 0.05))
                if _extract(image, fallback).getchannel("A").getbbox() is None:
                    # Last-resort corridor stays local to this bone; source alpha
                    # still decides which original artwork pixels are retained.
                    fallback = Image.new("L", image.size, 0)
                    d = ImageDraw.Draw(fallback)
                    half = max(3, round(w * 0.13))
                    d.line((a, b), fill=255, width=half * 2)
                    for px, py in (a, b):
                        d.ellipse((px-half, py-half, px+half, py+half), fill=255)
                masks[name] = fallback
        for name in ("head", "torso", "eyes", "mouth", "hair", "neck"):
            layer = _extract(image, masks[name])
            if layer.getchannel("A").getbbox() is None:
                if name == "head":
                    head = lm["head"]
                    fallback = Image.new("L", image.size, 0)
                    box = (round(head[0]*w), round(head[1]*h),
                           round(head[2]*w), round(head[3]*h))
                    ImageDraw.Draw(fallback).rounded_rectangle(
                        box, radius=max(3, round((box[2]-box[0])*.28)), fill=255)
                    masks[name] = fallback
                elif name == "torso":
                    fallback = Image.new("L", image.size, 0)
                    d = ImageDraw.Draw(fallback)
                    ls, rs = _pt(lm, "left_shoulder", image.size), _pt(lm, "right_shoulder", image.size)
                    lh, rh = _pt(lm, "left_hip", image.size), _pt(lm, "right_hip", image.size)
                    d.polygon([ls, rs, rh, lh], fill=255)
                    masks[name] = fallback
                elif name in ("eyes", "mouth"):
                    head = lm["head"]
                    fallback = Image.new("L", image.size, 0)
                    x1, x2 = round(head[0]*w), round(head[2]*w)
                    y1, y2 = round(head[1]*h), round(head[3]*h)
                    if name == "eyes":
                        box = (round(x1+(x2-x1)*.28), round(y1+(y2-y1)*.48),
                               round(x1+(x2-x1)*.72), round(y1+(y2-y1)*.70))
                    else:
                        box = (round(x1+(x2-x1)*.42), round(y1+(y2-y1)*.75),
                               round(x1+(x2-x1)*.58), round(y1+(y2-y1)*.91))
                    ImageDraw.Draw(fallback).rectangle(box, fill=255)
                    masks[name] = fallback
        return {name: _extract(image, mask) for name, mask in masks.items()}
    w, h = image.size
    lm = dict(DEFAULT_LANDMARKS)
    if rig and isinstance(rig.get("landmarks"), dict):
        lm.update(rig["landmarks"])
    if rig and rig.get("landmarks") and rig.get("calibration_status") != "reference_sheet_calibrated_front_bind_pose":
        raise ValueError("reference-sheet calibrated landmarks are required")
    parts = {}
    specs = _segment_specs(lm, image.size)
    if rig and rig.get("static_lower_body"):
        specs = [spec for spec in specs
                 if not spec[0].endswith(("_thigh", "_shin", "_foot"))]
    for name, a, b, radius, extend_start, extend_end in specs:
        parts[name] = _extract(image, _capsule_mask(
            image.size, a, b, radius, extend_start, extend_end))

    # Shared reference-landmark masks for every registered character. These
    # masks select only pixels already present in the source sprite.
    torso_mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(torso_mask)
    ls = _pt(lm, "left_shoulder", image.size)
    rs = _pt(lm, "right_shoulder", image.size)
    lh = _pt(lm, "left_hip", image.size)
    rh = _pt(lm, "right_hip", image.size)
    draw.polygon([(ls[0]-w*.035, ls[1]-h*.015),
                  (rs[0]+w*.035, rs[1]-h*.015),
                  (rh[0]+w*.025, rh[1]+h*.035),
                  (lh[0]-w*.025, lh[1]+h*.035)], fill=255)
    parts["torso"] = _extract(image, torso_mask)

    head = lm["head"]
    x1, y1, x2, y2 = (round(head[0]*w), round(head[1]*h),
                      round(head[2]*w), round(head[3]*h))
    head_mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(head_mask).rounded_rectangle(
        (x1, y1, x2, y2), radius=max(3, round((x2-x1)*.28)), fill=255)
    parts["head"] = _extract(image, head_mask)

    # Face and hair are independently exportable layers. The face feature
    # masks are conservative landmark windows, not newly drawn artwork.
    hair_region = Image.new("L", image.size, 0)
    ImageDraw.Draw(hair_region).polygon([
        (round(x1+(x2-x1)*.04), round(y1+(y2-y1)*.02)),
        (round(x1+(x2-x1)*.96), round(y1+(y2-y1)*.02)),
        (round(x1+(x2-x1)*.91), round(y1+(y2-y1)*.47)),
        (round(x1+(x2-x1)*.72), round(y1+(y2-y1)*.39)),
        (round(x1+(x2-x1)*.50), round(y1+(y2-y1)*.45)),
        (round(x1+(x2-x1)*.27), round(y1+(y2-y1)*.39)),
        (round(x1+(x2-x1)*.09), round(y1+(y2-y1)*.47)),
    ], fill=255)
    # Keep only dark source-art pixels in the hair region; this avoids
    # accidentally exporting forehead/skin as a second hair layer.
    hsv_saturation = image.convert("RGB").convert("HSV").getchannel("S")
    low_chroma = hsv_saturation.point(lambda value: 255 if value < 68 else 0)
    hair_mask = ImageChops.multiply(hair_region, low_chroma)
    dark = image.convert("RGB").convert("L").point(
        lambda value: 255 if value < 92 else 0)
    if rig and rig.get("rear_hair_polygons"):
        rear_region = Image.new("L", image.size, 0)
        rear_draw = ImageDraw.Draw(rear_region)
        for points in rig["rear_hair_polygons"]:
            rear_draw.polygon([(round(x*w), round(y*h)) for x, y in points], fill=255)
        hair_mask = ImageChops.lighter(hair_mask, ImageChops.multiply(rear_region, dark))
    parts["hair"] = _extract(image, hair_mask)

    for feature, box_f in (
        ("eyes", (x1+(x2-x1)*.20, y1+(y2-y1)*.38,
                  x1+(x2-x1)*.80, y1+(y2-y1)*.73)),
        ("mouth", (x1+(x2-x1)*.32, y1+(y2-y1)*.67,
                   x1+(x2-x1)*.68, y1+(y2-y1)*.97)),
    ):
        feature_region = Image.new("L", image.size, 0)
        ImageDraw.Draw(feature_region).rectangle(tuple(round(v) for v in box_f), fill=255)
        # Facial feature layers contain only dark ink pixels, not a rectangular
        # patch of skin/background. The original source pixels are preserved.
        feature_mask = ImageChops.multiply(feature_region, dark)
        parts[feature] = _extract(image, feature_mask)

    neck_mask = _capsule_mask(
        image.size, _pt(lm, "neck", image.size),
        _pt(lm, "shoulder_center", image.size), max(3, round(w*.045)),
        w*.025, w*.025)
    parts["neck"] = _extract(image, neck_mask)

    if rig and rig.get("static_lower_body"):
        lower = Image.new("L", image.size, 0)
        polygon = [(round(x*w), round(y*h)) for x,y in
                   rig.get("lower_body_polygon", [[.22,.55],[.78,.55],[.91,.99],[.09,.99]])]
        ImageDraw.Draw(lower).polygon(polygon, fill=255)
        parts["lower_body"] = _extract(image, lower)

    if rig and rig.get("rear_hair_polygons"):
        hair = Image.new("L", image.size, 0)
        d = ImageDraw.Draw(hair)
        for points in rig["rear_hair_polygons"]:
            d.polygon([(round(x*w), round(y*h)) for x,y in points], fill=255)
        parts["rear_hair"] = _extract(image, hair)

    if rig and rig.get("character_id") == "sharmin":
        # Keep Sharmin's braid and dupatta as separately exportable source-pixel
        # selections. Their contours remain reviewable rather than fabricated.
        braid = Image.new("L", image.size, 0)
        bx, by = _pt(lm, "braid_root", image.size)
        braid_draw = ImageDraw.Draw(braid)
        braid_draw.line((bx, by, round(w*.62), round(h*.43),
                         round(w*.61), round(h*.66)),
                        fill=255, width=max(3, round(w*.075)), joint="curve")
        parts["hair_and_braid"] = _extract(image, ImageChops.lighter(hair_mask, braid))
        drape = Image.new("L", image.size, 0)
        dx, dy = _pt(lm, "shoulder_drape", image.size)
        ImageDraw.Draw(drape).polygon([
            (round(w*.48), round(h*.31)), (round(w*.67), round(h*.32)),
            (round(w*.82), round(h*.66)), (round(w*.66), round(h*.73)),
            (dx, dy), (round(w*.46), round(h*.48))
        ], fill=255)
        parts["dupatta"] = _extract(image, drape)

    return parts


def rig_character_image(source: Image.Image, character_id: str,
                        action: str = "idle", phase: float = 0.0,
                        rig: dict | None = None) -> Image.Image:
    """Extract and articulate independent body-part layers from a full-body sprite."""
    image = source.convert("RGBA")
    w,h = image.size
    lm = dict(DEFAULT_LANDMARKS)
    if rig and isinstance(rig.get("landmarks"), dict):
        lm.update(rig["landmarks"])
    if rig and rig.get("landmarks") and rig.get("calibration_status") != "reference_sheet_calibrated_front_bind_pose":
        raise ValueError(f"{character_id}: reference-sheet calibrated landmarks are required; refusing generic provisional rig.")
    required = set(DEFAULT_LANDMARKS)
    if not required.issubset(lm):
        raise ValueError("রিগে প্রয়োজনীয় joint landmark নেই: "+", ".join(sorted(required-set(lm))))
    delta = dict(POSE_DELTAS.get(action, {}))
    if action in ("walk","run"):
        wave = math.sin(phase*(9.0 if action=="run" else 5.5))
        delta.update({
            "left_upper_arm":delta.get("left_upper_arm",0)+18*wave,
            "right_upper_arm":delta.get("right_upper_arm",0)-18*wave,
            "left_thigh":delta.get("left_thigh",0)+22*wave,
            "right_thigh":delta.get("right_thigh",0)-22*wave,
        })
    if character_id == "yamin":
        # Use the exact same pixel-preserving extracted layers as the export path,
        # so preview animation and downloadable cutouts cannot disagree.
        parts = extract_rig_parts(image, rig)
        canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
        # Back-to-front compositing: legs, torso, arms, then head.
        for name in ("left_thigh", "right_thigh", "left_shin", "right_shin",
                     "left_foot", "right_foot"):
            layer = parts[name]
            canvas.alpha_composite(_rotate_chain(layer, name, lm, image.size, delta))
        torso = parts["torso"]
        canvas.alpha_composite(_rotate_chain(torso, "torso", lm, image.size, delta))
        for name in ("left_upper_arm", "right_upper_arm",
                     "left_forearm", "right_forearm"):
            layer = parts[name]
            canvas.alpha_composite(_rotate_chain(layer, name, lm, image.size, delta))
        head = parts["head"]
        canvas.alpha_composite(_rotate_chain(head, "head", lm, image.size, delta))
        return canvas
    canvas = Image.new("RGBA", image.size, (0,0,0,0))
    # Rear legs, then torso, then arms, then head: standard cut-out depth order.
    # Sari/ghost-skirt characters keep their lower garment as one continuous
    # sprite so leg rotation cannot cut holes through the fabric.
    if rig and rig.get("static_lower_body"):
        lower_mask=Image.new("L",image.size,0)
        polygon=[(round(x*w),round(y*h)) for x,y in rig.get("lower_body_polygon",[[.22,.55],[.78,.55],[.91,.99],[.09,.99]])]
        ImageDraw.Draw(lower_mask).polygon(polygon,fill=255)
        canvas.alpha_composite(_extract(image,lower_mask))
    else:
        for name,a,b,r,es,ee in _segment_specs(lm,image.size)[:6]:
            canvas.alpha_composite(_rotate_chain(_extract(image,_capsule_mask(image.size,a,b,r,es,ee)),name,lm,image.size,delta))
    # Long rear hair is an identity-defining silhouette; draw it behind the
    # torso and arms so the face/head can still rotate independently.
    if rig and rig.get("rear_hair_polygons"):
        for points in rig["rear_hair_polygons"]:
            hair_mask=Image.new("L",image.size,0)
            poly=[(round(x*w),round(y*h)) for x,y in points]
            ImageDraw.Draw(hair_mask).polygon(poly,fill=255)
            canvas.alpha_composite(_extract(image,hair_mask))
    torso_mask = Image.new("L", image.size, 0)
    d = ImageDraw.Draw(torso_mask)
    ls=_pt(lm,"left_shoulder",image.size); rs=_pt(lm,"right_shoulder",image.size)
    lh=_pt(lm,"left_hip",image.size); rh=_pt(lm,"right_hip",image.size)
    # Shoulder/hip overlap is wider than the visible joint to avoid seams.
    d.polygon([(ls[0]-w*.035,ls[1]-h*.015),(rs[0]+w*.035,rs[1]-h*.015),
               (rh[0]+w*.025,rh[1]+h*.035),(lh[0]-w*.025,lh[1]+h*.035)],fill=255)
    hip=_pt(lm,"hip_center",image.size)
    canvas.alpha_composite(_rotate_chain(_extract(image,torso_mask),"torso",lm,image.size,delta))
    for name,a,b,r,es,ee in _segment_specs(lm,image.size)[6:]:
        canvas.alpha_composite(_rotate_chain(_extract(image,_capsule_mask(image.size,a,b,r,es,ee)),name,lm,image.size,delta))
    headbox=lm["head"]
    hm=Image.new("L",image.size,0)
    # A softly rounded head silhouette retains the hairstyle better than a
    # generic circular crop while still allowing a small head turn.
    hb=(round(headbox[0]*w),round(headbox[1]*h),round(headbox[2]*w),round(headbox[3]*h))
    ImageDraw.Draw(hm).rounded_rectangle(hb,radius=max(3,round((hb[2]-hb[0])*.28)),fill=255)
    neck=_pt(lm,"neck",image.size)
    canvas.alpha_composite(_rotate_chain(_extract(image,hm),"head",lm,image.size,delta))
    # Sharmin's long braid and dupatta are identity-defining accessories.
    # Keep the braid as a separate, gently overlapping overlay so torso cuts
    # do not erase it at the shoulder/chest.
    if character_id == "sharmin":
        braid=Image.new("L",image.size,0)
        bx,by=_pt(lm,"braid_root",image.size)
        ex,ey=round(w*.61),round(h*.63)
        ImageDraw.Draw(braid).line((bx,by,round(w*.62),round(h*.43),ex,ey),
                                   fill=255,width=max(4,round(w*.10)),joint="curve")
        for cx,cy in ((bx,by),(round(w*.62),round(h*.43)),(ex,ey)):
            ImageDraw.Draw(braid).ellipse((cx-w*.045,cy-w*.045,cx+w*.045,cy+w*.045),fill=255)
        canvas.alpha_composite(_rotate_chain(_extract(image,braid),"head",lm,image.size,delta))
    return canvas

def load_character_rig(character_id: str) -> dict | None:
    path=Path(__file__).resolve().parent/"rigs"/"character_rigs.json"
    try:
        data=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return None
    return next((r for r in data.get("rigs",[]) if r.get("character_id")==character_id),None)
