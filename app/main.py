from pathlib import Path
import io
import json
import re
import zipfile
import unicodedata
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
try:
    from .sprite_engine import build_sprite_library
    from .rig_engine import solve_character_pose, validate_rig, POSES
    from .rig_renderer import rig_character_image, extract_rig_parts
except ImportError:
    from sprite_engine import build_sprite_library
    from rig_engine import solve_character_pose, validate_rig, POSES
    from rig_renderer import rig_character_image, extract_rig_parts
try:
    from .motion_engine import build_motion_plan
    from .animation_engine import sample_animation, animation_catalog
    from .environment_engine import render_environment, environment_catalog
    from .speech_engine import generate_story_audio, build_lip_sync, infer_emotion
    from .video_engine import render_story_video
except ImportError:  # support running from inside the app directory
    from motion_engine import build_motion_plan
    from animation_engine import sample_animation, animation_catalog
    from environment_engine import render_environment, environment_catalog
    from speech_engine import generate_story_audio, build_lip_sync, infer_emotion
    from video_engine import render_story_video

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Bangla 2D Cartoon Maker")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
REGISTRY = json.loads((ROOT / "characters.json").read_text(encoding="utf-8"))
RIGS = json.loads((ROOT / "rigs" / "character_rigs.json").read_text(encoding="utf-8"))

class StoryRequest(BaseModel):
    story: str = Field(max_length=120000)

class RigPoseRequest(BaseModel):
    character_id: str
    pose: str = "neutral"
    overrides: dict[str, float] = {}

class AnimationSampleRequest(BaseModel):
    character_id: str
    action: str
    elapsed_ms: float = 0
    loop: bool | None = None

class SpeechGenerateRequest(BaseModel):
    story: str = Field(max_length=120000)
    voice_ids: dict[str, str]
    api_key: str | None = None
    model: str = "s2.1-pro-free"

class VideoRenderRequest(BaseModel):
    story: str = Field(max_length=120000)
    audio_id: str | None = Field(default=None, max_length=32)
    duration_seconds: int | None = Field(default=None, ge=8, le=300)

ALL_CHARACTERS = REGISTRY["main_characters"] + REGISTRY["supporting_characters"]

# Bangla/English action vocabulary. These are planning hints, not rendered animation yet.
ACTION_RULES = [
    (("হাঁট", "হেঁটে", "চলতে লাগ", "এগিয়ে গেল", "এগিয়ে গেল"), "walk", "হাঁটা"),
    (("দৌড়", "দৌড়", "ছুটে"), "run", "দৌড়ানো"),
    (("বসে", "বসল", "বসে গেল", "বসলো", "বসেছে", "বসেছিল"), "sit", "বসা"),
    (("উঠে দাঁড়", "দাঁড়াল", "দাঁড়াল", "দাঁড়িয়ে"), "stand", "দাঁড়ানো"),
    (("তাকাল", "তাকিয়ে", "চেয়ে দেখ", "দেখল", "দেখলো"), "look", "তাকানো"),
    (("মুখ ফির", "ঘুরে তাক", "পেছনে ফির"), "turn", "মুখ ঘোরানো"),
    (("হাত নাড়", "হাত নেড়ে", "ইশারা কর", "আঙুল দেখ"), "gesture", "হাতের ইশারা"),
    (("মারল", "ধাক্কা দিল", "লাথি"), "action", "শারীরিক কাজ"),
    (("হাসল", "হেসে", "হাসতে"), "laugh", "হাসি"),
    (("কাঁদল", "কেঁদে", "চোখের পানি", "কান্না"), "cry", "কান্না"),
    (("চিৎকার", "চেঁচিয়ে", "চেঁচিয়ে"), "shout", "চিৎকার"),
    (("ফিসফিস", "আস্তে বল"), "whisper", "ফিসফিস"),
    (("খুশি", "আনন্দে", "খুশিতে"), "happy", "খুশি"),
    (("রাগ", "ক্ষিপ্ত", "রেগে"), "angry", "রাগ"),
    (("ভয় পেল", "ভয় পেল", "ভয়ে", "ভয়ে", "ভীত"), "scared", "ভয়"),
    (("অবাক", "চমকে", "হতবাক"), "surprised", "অবাক"),
    (("ঘুমাল", "ঘুমিয়ে", "ঘুমিয়ে"), "sleep", "ঘুম"),
    (("খেলতে", "খেলল", "খেললো"), "play", "খেলা"),
]
ENV_RULES = [
    (("বৃষ্টি", "বৃষ্টির"), "rain", "বৃষ্টি"),
    (("বজ্র", "বিদ্যুৎ চমকাল", "মেঘ ডাক"), "storm", "ঝড়/বজ্রপাত"),
    (("নদী", "পুকুর", "খাল", "পানি", "জল"), "water", "পানি/জলাশয়"),
    (("পাখি", "কাক", "চড়ুই", "চড়ুই"), "birds", "পাখি"),
    (("গরু", "ছাগল", "হাঁস", "মুরগি"), "animals", "প্রাণী"),
    (("গাছ", "পাতা", "বাতাসে"), "trees", "গাছপালা/বাতাস"),
    (("রাত", "চাঁদ", "তারকা", "অন্ধকার"), "night", "রাতের পরিবেশ"),
    (("সকাল", "সূর্য", "ভোর"), "day", "দিনের আলো"),
    (("আগুন", "ধোঁয়া", "ধোঁয়া"), "fire", "আগুন/ধোঁয়া"),
    (("বাজার", "দোকান"), "market", "বাজার"),
    (("ঘর", "বাড়ি", "বাড়ি", "রান্নাঘর"), "house", "বাড়ি/ঘর"),
]

def character_aliases(char: dict):
    """Return approved Bengali spellings, falling back to the canonical name."""
    aliases = char.get("aliases_bn") or [char["name_bn"]]
    return sorted(set(aliases + [char["name_bn"]]), key=len, reverse=True)

def find_character(text: str):
    """Find the most specific character-name match in a label or sentence."""
    matches = []
    for char in ALL_CHARACTERS:
        for alias in character_aliases(char):
            if alias and alias in text:
                matches.append((len(alias), char))
                break
    return max(matches, key=lambda item: item[0])[1] if matches else None

def find_characters(text: str):
    """Find every distinct registered character mentioned in a scene."""
    found = []
    for char in ALL_CHARACTERS:
        if any(alias in text for alias in character_aliases(char)):
            found.append(char["id"])
    return found

def detect_terms(text: str, rules):
    found = []
    lowered = text.lower()
    for variants, code, label in rules:
        if any(term.lower() in lowered for term in variants):
            found.append({"code": code, "label_bn": label})
    return found

def parse_dialogues(story: str):
    """Parse dialogue labels consistently and avoid false speaker-review warnings."""
    rows = []
    metadata_labels = {
        "স্থান", "সময়", "সময়", "উপস্থিত চরিত্র", "কাজ", "দৃশ্য",
        "scene", "location", "time", "characters", "action"
    }
    generic_speakers = {
        "বন্ধু", "বর্ণনা", "বর্ণনাকারী", "narrator", "voiceover",
        "voice over", "বয়ান", "বয়ান"
    }
    for source_line, raw in enumerate(story.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith(("#", "---", "—")):
            continue
        match = re.match(r"^([^:：]{1,35})[:：]\s*(.*)$", line)
        if not match:
            continue
        label, spoken = match.group(1).strip(), match.group(2).strip()
        normalized_label = unicodedata.normalize(
            "NFC", re.sub(r"\s+", " ", label)
        ).strip().casefold()
        if normalized_label in metadata_labels or not spoken:
            continue
        direct = find_character(unicodedata.normalize("NFC", label))
        is_generic = (
            normalized_label in generic_speakers
            or re.fullmatch(r"বন্ধু(?:\s*[-#]?\s*\d+)?", normalized_label) is not None
        )
        rows.append({
            "speaker_label": label,
            "text": spoken,
            "voice_slot": direct["voice_slot"] if direct else "friend",
            "visual_character": direct["id"] if direct else None,
            # Generic friend/narration labels intentionally use the friend voice
            # and do not require a fixed visual character identity.
            "needs_review": direct is None and not is_generic,
            "source_line": source_line
        })
    return rows

@app.get("/", response_class=HTMLResponse)
def home():
    return (ROOT / "templates" / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Bangla 2D Cartoon Maker", "planning_version": 1, "story_parser_version": 3, "sprite_extraction_version": 1, "rig_engine_version": 2, "animation_engine_version": 1, "speech_engine_version": 1, "video_engine_version": 2, "registered_character_count": len(ALL_CHARACTERS), "features": ["character_alias_matching", "dialogue_parsing", "scene_planning", "scene_dialogue_line_mapping", "motion_planning", "green_screen_sprite_extraction", "sprite_library_zip", "skeletal_rig", "forward_kinematics", "pose_preview", "timed_skeletal_animation", "19_animation_clips", "animated_environment_previews", "svg_environment_library", "fish_audio_multi_voice_tts", "bengali_lip_sync_timeline", "emotion_directed_dialogue", "mp4_storyboard_render", "animated_character_pose_sprites", "joint_attached_cutout_rig", "13_bone_character_skeleton", "artwork_mouth_shape_lip_sync", "optional_voice_audio_mux"], "render_capabilities": {"mp4": "joint_rigged_character_art_environment_and_captions", "character_art_animation": True, "joint_rig_artwork": True, "artwork_lip_sync": True, "phoneme_accurate_lip_sync": False, "sprite_part_alignment": "reference_sheet_calibrated_front_bind_pose_for_all_registered_characters"}, "limits": {"story_characters": 120000, "video_seconds": 300, "speech_utterances": 500}}

@app.get("/api/characters")
def characters():
    return REGISTRY

@app.post("/api/parse")
def parse_story(req: StoryRequest):
    return {"dialogues": parse_dialogues(req.story),
            "note": "এটি প্রাথমিক নিয়মভিত্তিক পার্সার। অস্পষ্ট বক্তা হাতে যাচাই করতে হবে।"}

@app.post("/api/plan")
def plan_story(req: StoryRequest):
    story = req.story.strip()
    if not story:
        return {"scenes": [], "dialogues": [], "summary": {"scene_count": 0, "dialogue_count": 0}}
    dialogues = parse_dialogues(story)
    # Keep original line ranges so dialogue is assigned to exactly one scene.
    lines = story.splitlines()
    paragraph_blocks = []
    current = []
    start_line = None
    for line_number, raw_line in enumerate(lines, start=1):
        if raw_line.strip():
            if start_line is None:
                start_line = line_number
            current.append(raw_line.strip())
        elif current:
            paragraph_blocks.append({"text": "\n".join(current),
                                     "start_line": start_line,
                                     "end_line": line_number - 1})
            current = []
            start_line = None
    if current:
        paragraph_blocks.append({"text": "\n".join(current),
                                 "start_line": start_line,
                                 "end_line": len(lines)})
    # Preserve the earlier line-by-line fallback when there are no blank separators.
    if len(paragraph_blocks) == 1 and len([x for x in lines if x.strip()]) > 1:
        paragraph_blocks = [
            {"text": raw.strip(), "start_line": n, "end_line": n}
            for n, raw in enumerate(lines, start=1) if raw.strip()
        ]
    scenes = []
    for index, block in enumerate(paragraph_blocks, start=1):
        paragraph = block["text"]
        chars = find_characters(paragraph)
        actions = detect_terms(paragraph, ACTION_RULES)
        environment = detect_terms(paragraph, ENV_RULES)
        scene_dialogues = [
            d for d in dialogues
            if block["start_line"] <= d["source_line"] <= block["end_line"]
            and d["speaker_label"] != "বর্ণনা"
        ]
        scenes.append({
            "scene_number": index,
            "source_line_start": block["start_line"],
            "source_line_end": block["end_line"],
            "narration": paragraph,
            "characters": chars,
            "actions": actions,
            "environment": environment,
            "dialogue_count": len(scene_dialogues),
            "needs_review": not chars or not actions
        })
    return {
        "scenes": scenes,
        "dialogues": dialogues,
        "summary": {
            "scene_count": len(scenes),
            "dialogue_count": len(dialogues),
            "characters_found": sorted({c for scene in scenes for c in scene["characters"]}),
            "scenes_need_review": sum(1 for scene in scenes if scene["needs_review"])
        },
        "notice": "দৃশ্য, সংলাপ, চরিত্র ও পরিবেশ শনাক্ত করার প্রাথমিক পরিকল্পনা। শনাক্ত করা হাঁটা/দৌড়/বসা/দাঁড়ানোর মতো কিছু কাজ MP4-তে pose-sprite দিয়ে দেখানো হয়; সব action এখনও সমর্থিত নয়।"
    }


@app.post("/api/motion-plan")
def motion_plan(req: StoryRequest):
    """Return rig-independent motion timelines for the detected story scenes."""
    planned = plan_story(req)
    motion = build_motion_plan(planned["scenes"])
    return {
        "summary": planned["summary"],
        "motion_plan": motion,
    }


@app.get("/api/rigs")
def character_rigs():
    """Describe the identity-locked rigs and their required sprite parts."""
    return RIGS


@app.post("/api/sprites/segment-library")
def segment_character_library():
    """Extract separate foreground pose sprites from the installed green-screen sheets."""
    try:
        return build_sprite_library(ALL_CHARACTERS, ROOT / "static")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"স্প্রাইট তৈরি করা যায়নি: {exc}")


@app.get("/api/sprites/manifest")
def sprite_manifest():
    path = ROOT / "static" / "generated_sprites" / "manifest.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="এখনো স্প্রাইট তৈরি হয়নি।")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/sprites/download")
def download_sprite_library():
    path = ROOT / "static" / "generated_sprites" / "sprite_library.zip"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="এখনো স্প্রাইট ZIP তৈরি হয়নি।")
    return FileResponse(path, media_type="application/zip", filename="bangla_cartoon_sprite_library.zip")


@app.get("/api/rigs/parts/{character_id}.zip")
def download_rig_parts(character_id: str):
    """Export the named transparent joint cutouts for one approved character."""
    character = next((item for item in ALL_CHARACTERS if item.get("id") == character_id), None)
    if character is None:
        raise HTTPException(status_code=404, detail="চরিত্র পাওয়া যায়নি।")
    try:
        from .character_renderer import load_sprite_manifest, _choose_pose
    except ImportError:
        from character_renderer import load_sprite_manifest, _choose_pose
    library = load_sprite_manifest(ROOT / "static")
    if not library.get(character_id):
        build_sprite_library(ALL_CHARACTERS, ROOT / "static")
        library = load_sprite_manifest(ROOT / "static")
    entries = library.get(character_id) or []
    if not entries:
        raise HTTPException(status_code=404, detail="চরিত্রের মূল pose sprite পাওয়া যায়নি।")
    entry = _choose_pose(entries, "idle", 0.0)
    source_path = ROOT / "static" / "generated_sprites" / character_id / entry["file"]
    rig = next((item for item in RIGS.get("rigs", [])
                if item.get("character_id") == character_id), None)
    try:
        from PIL import Image
        with Image.open(source_path) as opened:
            source = opened.convert("RGBA").copy()
        parts = extract_rig_parts(source, rig)
        archive_buffer = io.BytesIO()
        with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            manifest = {
                "character_id": character_id,
                "source_sprite": entry["file"],
                "coordinate_space": "same_canvas_as_source",
                "parts": [],
                "part_stats": {},
                "missing_or_empty_required_parts": [],
                "visual_review_required": True,
                "warnings": [
                    "এটি স্বয়ংক্রিয় pixel-mask export; প্রতিটি অঙ্গের সীমানা reference image-এর সঙ্গে হাতে মিলিয়ে দেখা প্রয়োজন।"
                ],
            }
            for name, layer in parts.items():
                output = io.BytesIO()
                layer.save(output, format="PNG")
                filename = f"{name}.png"
                archive.writestr(filename, output.getvalue())
                manifest["parts"].append(filename)
                alpha = layer.getchannel("A")
                alpha_bbox = alpha.getbbox()
                manifest["part_stats"][name] = {
                    "alpha_bbox": list(alpha_bbox) if alpha_bbox else None,
                    "nontransparent_pixel_count": alpha.width * alpha.height - alpha.histogram()[0],
                }
            required_parts = (rig or {}).get("parts_required", [])
            manifest["missing_or_empty_required_parts"] = [
                name for name in required_parts
                if name not in parts or parts[name].getchannel("A").getbbox() is None
            ]
            archive.writestr("parts_manifest.json",
                             json.dumps(manifest, ensure_ascii=False, indent=2))
        return Response(content=archive_buffer.getvalue(),
                        media_type="application/zip",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{character_id}_rig_parts.zip"'})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"আলাদা rig cutout তৈরি হয়নি: {exc}")


@app.get("/api/rigs/status")
def rig_status():
    """Return structural validation for every registered skeletal rig."""
    results = []
    for rig in RIGS.get("rigs", []):
        status = validate_rig(rig)
        results.append({
            **status,
            "display_name": rig.get("display_name"),
            "parts_required": rig.get("parts_required", []),
            "pivot_points": rig.get("pivot_points", []),
            "identity_lock": rig.get("identity_lock", True),
            "reference_note": rig.get("reference_note"),
        })
    return {
        "version": 1,
        "rigs": results,
        "pose_library": sorted(POSES),
        "notice": "এই ফলাফল bone hierarchy ও landmark metadata-এর কাঠামোগত পরীক্ষা; reference sheet-এর সঙ্গে pixel-level alignment এখনও হাতে visual QA করা হয়নি।",
        "visual_review_required": True,
        "valid_rig_count": sum(1 for item in results if item["valid"]),
        "total_rig_count": len(results)
    }


@app.get("/api/rigs/art-preview/{character_id}")
def rig_art_preview(character_id: str, pose: str = "neutral"):
    """Render the real character artwork with its attached cutout-bone rig."""
    character = next((item for item in ALL_CHARACTERS if item.get("id") == character_id), None)
    if character is None:
        raise HTTPException(status_code=404, detail="চরিত্র পাওয়া যায়নি।")
    try:
        from .character_renderer import load_sprite_manifest, _choose_pose
    except ImportError:
        from character_renderer import load_sprite_manifest, _choose_pose
    library = load_sprite_manifest(ROOT / "static")
    if not library.get(character_id):
        build_sprite_library(ALL_CHARACTERS, ROOT / "static")
        library = load_sprite_manifest(ROOT / "static")
    entries = library.get(character_id) or []
    if not entries:
        raise HTTPException(status_code=404, detail="চরিত্রের pose sprite পাওয়া যায়নি।")
    bind_pose = _choose_pose(entries, pose, 0.0)
    sprite_path = ROOT / "static" / "generated_sprites" / character_id / bind_pose["file"]
    try:
        from PIL import Image
        with Image.open(sprite_path) as source:
            sprite = source.convert("RGBA").copy()
        ratio = min(360 / max(1, sprite.height), 300 / max(1, sprite.width))
        sprite = sprite.resize((max(1, int(sprite.width*ratio)), max(1, int(sprite.height*ratio))), Image.Resampling.LANCZOS)
        rig = next((item for item in RIGS.get("rigs", []) if item.get("character_id") == character_id), None)
        action_alias = {"neutral":"idle","wave":"gesture","walk_left":"walk","walk_right":"walk","look_left":"look","look_right":"look","point":"gesture"}
        rendered = rig_character_image(sprite, character_id, action=action_alias.get(pose, pose), rig=rig)
        canvas = Image.new("RGBA", (400, 440), (245, 248, 250, 255))
        canvas.alpha_composite(rendered, ((400-rendered.width)//2, (420-rendered.height)//2))
        output = io.BytesIO()
        canvas.save(output, format="PNG")
        return Response(content=output.getvalue(), media_type="image/png")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"রিগড চরিত্র প্রিভিউ তৈরি হয়নি: {exc}")


@app.post("/api/rigs/solve")
def solve_rig_pose(req: RigPoseRequest):
    """Calculate normalized joint and bone positions for a named character pose."""
    rig = next((item for item in RIGS.get("rigs", [])
                if item.get("character_id") == req.character_id), None)
    if rig is None:
        raise HTTPException(status_code=404, detail="এই চরিত্রের রিগ পাওয়া যায়নি।")
    try:
        return solve_character_pose(rig, req.pose, req.overrides)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))



@app.get("/api/animation/catalog")
def animation_actions():
    """List available time-based skeletal animation clips."""
    return {
        "actions": animation_catalog(),
        "notice": "সমর্থিত pose-এ calibrated character artwork-এর cutout limb layer parent-child hierarchy মেনে ঘোরানো হয়; শাড়ি-পরা চরিত্রের lower garment স্থির থাকে।"
    }


@app.post("/api/animation/sample")
def sample_character_animation(req: AnimationSampleRequest):
    """Evaluate a character animation clip at a specific elapsed time."""
    rig = next((item for item in RIGS.get("rigs", [])
                if item.get("character_id") == req.character_id), None)
    if rig is None:
        raise HTTPException(status_code=404, detail="এই চরিত্রের রিগ পাওয়া যায়নি।")
    try:
        return sample_animation(rig, req.action, req.elapsed_ms, req.loop)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/environment/catalog")
def environment_actions():
    return {"effects": environment_catalog(),
            "notice": "এগুলো SVG-ভিত্তিক পরিবেশ প্রিভিউ; MP4 ভিডিও রেন্ডার নয়।"}

@app.get("/api/environment/preview/{effect}", response_class=HTMLResponse)
def environment_preview(effect: str):
    try:
        return HTMLResponse(render_environment(effect))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/speech/plan")
def speech_plan(req: StoryRequest):
    """Return speaker/emotion assignments and estimated Bengali mouth cues."""
    rows = parse_dialogues(req.story)
    cursor = 0
    segments = []
    for index, row in enumerate(rows):
        text = row.get("text", "").strip()
        if not text:
            continue
        duration = max(650, min(6500, len(text) * 115))
        segments.append({
            "index": index + 1, "speaker_label": row["speaker_label"],
            "voice_slot": row["voice_slot"], "visual_character": row.get("visual_character"), "text": text,
            "emotion": infer_emotion(text), "start_ms": cursor,
            "end_ms": cursor + duration, "duration_ms": duration,
            "lip_sync": build_lip_sync(text, cursor, duration),
            "source_line": row.get("source_line"),
        })
        cursor += duration + 180
    return {
        "segments": segments,
        "duration_estimate_ms": max(0, cursor - 180) if segments else 0,
        "notice": "এটি আনুমানিক ভয়েস ও মুখের নড়াচড়ার পরিকল্পনা; আসল অডিও তৈরি হলে প্রকৃত অডিও দৈর্ঘ্য দিয়ে টাইমলাইন তৈরি হবে।",
    }


@app.post("/api/speech/generate")
def generate_speech(req: SpeechGenerateRequest):
    """Generate each parsed utterance with its assigned Fish Audio voice."""
    if req.model not in ("s2.1-pro-free", "s3-pro-free", "s2.1-pro", "s3-pro"):
        raise HTTPException(status_code=422, detail="Fish Audio model নির্বাচনটি সমর্থিত নয়।")
    if not req.story.strip():
        raise HTTPException(status_code=422, detail="আগে সম্পূর্ণ গল্প দিন।")
    rows = parse_dialogues(req.story.strip())
    try:
        result = generate_story_audio(rows, req.voice_ids, req.api_key, req.model)
        timeline_path = Path(result["audio_path"]).with_suffix(".json")
        timeline_path.write_text(
            json.dumps(result["segments"], ensure_ascii=False), encoding="utf-8"
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {key: value for key, value in result.items() if key != "audio_path"}


@app.get("/api/speech/audio/{audio_id}")
def get_speech_audio(audio_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", audio_id):
        raise HTTPException(status_code=404, detail="অডিও পাওয়া যায়নি।")
    path = Path("/tmp/bangla-cartoon-audio") / f"{audio_id}.wav"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="অডিওটি সার্ভারে আর পাওয়া যাচ্ছে না। আবার তৈরি করুন।")
    return FileResponse(path, media_type="audio/wav", filename="bangla-cartoon-voice.wav")


@app.post("/api/video/render")
def render_video(req: VideoRenderRequest):
    """Render a story MP4 with character pose sprites and optional timed mouth overlays."""
    story = req.story.strip()
    if not story:
        raise HTTPException(status_code=422, detail="আগে সম্পূর্ণ গল্প দিন।")
    if len(story) > 120000:
        raise HTTPException(status_code=413, detail="গল্পটি অনেক বড়; ১,২০,০০০ অক্ষরের মধ্যে দিন।")
    audio_path = None
    speech_segments = []
    if req.audio_id:
        if not re.fullmatch(r"[0-9a-f]{32}", req.audio_id):
            raise HTTPException(status_code=422, detail="অডিও আইডি সঠিক নয়।")
        candidate = Path("/tmp/bangla-cartoon-audio") / f"{req.audio_id}.wav"
        if not candidate.is_file():
            raise HTTPException(status_code=404, detail="এই অডিওটি সার্ভারে পাওয়া যায়নি। আগে আবার ভয়েস তৈরি করুন।")
        audio_path = str(candidate)
        timeline_path = candidate.with_suffix(".json")
        if timeline_path.is_file():
            try:
                speech_segments = json.loads(timeline_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                speech_segments = []
    planned = plan_story(StoryRequest(story=story))
    if not planned.get("scenes"):
        raise HTTPException(status_code=422, detail="গল্প থেকে কোনো দৃশ্য তৈরি হয়নি।")
    try:
        sprite_manifest_path = ROOT / "static" / "generated_sprites" / "manifest.json"
        if not sprite_manifest_path.is_file():
            build_sprite_library(ALL_CHARACTERS, ROOT / "static")
        result = render_story_video(
            planned["scenes"], audio_path, req.duration_seconds,
            speech_segments=speech_segments, static_root=ROOT / "static"
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"ভিডিও রেন্ডার ব্যর্থ: {exc}")
    return result


@app.get("/api/video/download/{video_id}")
def download_video(video_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", video_id):
        raise HTTPException(status_code=404, detail="ভিডিও পাওয়া যায়নি।")
    path = Path("/tmp/bangla-cartoon-renders") / f"{video_id}.mp4"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="ভিডিওটি সার্ভারে আর নেই। আবার তৈরি করুন।")
    return FileResponse(path, media_type="video/mp4", filename="bangla_cartoon_story.mp4")
