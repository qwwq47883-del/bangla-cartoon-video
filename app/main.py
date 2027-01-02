from pathlib import Path
import io
import json
import re
import threading
import zipfile
import unicodedata
import uuid
from fastapi import FastAPI, HTTPException, BackgroundTasks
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
    from .scene_library import infer_scene, catalog_summary, search_scenes
except ImportError:
    from scene_library import infer_scene, catalog_summary, search_scenes
try:
    from .motion_engine import build_motion_plan
    from .animation_engine import sample_animation, animation_catalog
    from .environment_engine import render_environment, environment_catalog
    from .speech_engine import build_lip_sync, infer_emotion
    from .video_engine import render_story_video
except ImportError:  # support running from inside the app directory
    from motion_engine import build_motion_plan
    from animation_engine import sample_animation, animation_catalog
    from environment_engine import render_environment, environment_catalog
    from speech_engine import build_lip_sync, infer_emotion
    from video_engine import render_story_video

ROOT = Path(__file__).resolve().parent
RENDER_LOCK = threading.Lock()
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

class VideoRenderRequest(BaseModel):
    story: str = Field(max_length=120000)
    duration_seconds: int | None = Field(default=None, ge=8, le=300)

ALL_CHARACTERS = REGISTRY["main_characters"] + REGISTRY["supporting_characters"]

VIDEO_JOBS: dict[str, dict] = {}
VIDEO_JOBS_LOCK = threading.Lock()
VIDEO_SUBMIT_LOCK = threading.Lock()
VIDEO_JOB_DIR = Path("/tmp/bangla-cartoon-video-jobs")
VIDEO_JOB_DIR.mkdir(parents=True, exist_ok=True)

def _save_video_job(job_id: str, data: dict):
    path = VIDEO_JOB_DIR / f"{job_id}.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)

def _read_video_job(job_id: str) -> dict | None:
    path = VIDEO_JOB_DIR / f"{job_id}.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

def _run_video_job(job_id: str, story: str, duration_seconds: int | None):
    with RENDER_LOCK:
        data = _read_video_job(job_id) or {"story": story, "duration_seconds": duration_seconds}
        data.update({"status": "running", "error": None})
        _save_video_job(job_id, data)
        with VIDEO_JOBS_LOCK:
            VIDEO_JOBS[job_id] = data
        try:
            planned = plan_story(StoryRequest(story=story))
            if not planned.get("scenes"):
                raise ValueError("গল্প থেকে কোনো দৃশ্য তৈরি হয়নি।")
            sprite_manifest_path = ROOT / "static" / "generated_sprites" / "manifest.json"
            if not sprite_manifest_path.is_file():
                build_sprite_library(ALL_CHARACTERS, ROOT / "static")
            speech_segments = build_silent_lip_sync(story, planned["scenes"], duration_seconds)
            result = render_story_video(planned["scenes"], total_seconds=duration_seconds,
                                        speech_segments=speech_segments, static_root=ROOT / "static")
            data.update({"status": "completed", "result": result, "error": None})
        except Exception as exc:
            data.update({"status": "failed", "error": str(exc)[:1200]})
        _save_video_job(job_id, data)
        with VIDEO_JOBS_LOCK:
            VIDEO_JOBS[job_id] = data

@app.on_event("startup")
def resume_interrupted_video_jobs():
    # Render may restart the web process while FFmpeg is working. Restore queued
    # and interrupted jobs from disk and restart them instead of losing job IDs.
    for path in VIDEO_JOB_DIR.glob("*.json"):
        try:
            job_id = path.stem
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("status") not in {"queued", "running"}:
                continue
            story = str(data.get("story") or "")
            if not story:
                data.update({"status": "failed", "error": "রিস্টার্টের পর গল্পের তথ্য পাওয়া যায়নি।"})
                _save_video_job(job_id, data)
                continue
            data["status"] = "queued"
            _save_video_job(job_id, data)
            with VIDEO_JOBS_LOCK:
                VIDEO_JOBS[job_id] = data
            threading.Thread(
                target=_run_video_job,
                args=(job_id, story, data.get("duration_seconds")),
                daemon=True,
                name=f"video-render-{job_id[:8]}"
            ).start()
        except (OSError, json.JSONDecodeError):
            continue

# Bangla/English action vocabulary. These are planning hints, not rendered animation yet.
ACTION_RULES = [
    (("হাঁট", "হেঁটে", "হাঁটছে", "হাঁটতে", "চলতে লাগ", "এগিয়ে গেল", "এগিয়ে গেল", "এগিয়ে যাচ্ছে", "এগিয়ে যাচ্ছে", "পায়ে হেঁটে", "পায়ে হেঁটে"), "walk", "হাঁটা"),
    (("দৌড়", "দৌড়", "দৌড়াচ্ছে", "দৌড়াচ্ছে", "দৌড়াতে", "দৌড়াতে", "ছুটে", "ছুটছে", "ছুটতে"), "run", "দৌড়ানো"),
    (("বসে", "বসল", "বসে গেল", "বসলো", "বসেছে", "বসেছিল", "বসছে", "বসতে", "বসে আছে", "বসে পড়ল", "বসে পড়ল"), "sit", "বসা"),
    (("উঠে দাঁড়", "উঠে দাঁড়", "দাঁড়াল", "দাঁড়াল", "দাঁড়িয়ে", "দাঁড়িয়ে", "দাঁড়িয়ে আছে", "দাঁড়িয়ে আছে", "দাঁড়াচ্ছে", "দাঁড়াচ্ছে"), "stand", "দাঁড়ানো"),
    (("তাকাল", "তাকিয়ে", "তাকিয়ে", "তাকাচ্ছে", "চেয়ে দেখ", "চেয়ে দেখ", "দেখল", "দেখলো", "দেখছে", "দেখতে লাগল"), "look", "তাকানো"),
    (("মুখ ফির", "ঘুরে তাক", "পেছনে ফির", "ঘুরল", "ঘুরে গেল", "ঘুরছে", "পেছন ফিরে"), "turn", "মুখ ঘোরানো"),
    (("হাত নাড়", "হাত নেড়ে", "হাত নাড়", "হাত নেড়ে", "হাত নাড়ছে", "ইশারা কর", "আঙুল দেখ", "হাত তুল", "হাত উঠাল"), "gesture", "হাতের ইশারা"),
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
    (("বাজার", "হাট"), "market", "বাজার"),
    (("দোকান", "দোকানি", "দোকানে"), "shop", "দোকান"),
    (("স্কুল", "বিদ্যালয়", "বিদ্যালয়", "ক্লাসরুম"), "school", "স্কুল"),
    (("ধানের মাঠ", "ফসলের মাঠ", "ক্ষেত", "ধানক্ষেত"), "field", "মাঠ"),
    (("রাস্তা", "পথ", "সড়ক", "সড়ক"), "road", "রাস্তা"),
    (("রান্নাঘর", "চুলা", "রান্না ঘর"), "kitchen", "রান্নাঘর"),
    (("বাঁশঝাড়", "বাঁশঝাড়", "বন", "জঙ্গল"), "forest", "বন/বাঁশঝাড়"),
    (("উঠান", "উঠোন", "আঙিনা"), "courtyard", "বাড়ির উঠান"),
    (("ফসল", "চাষের জমি", "কৃষিজমি", "ধান"), "farm", "ফসলের ক্ষেত"),
    (("সেতু", "ব্রিজ", "পুল"), "bridge", "সেতু"),
    (("ঘর", "বাড়ি", "বাড়ি"), "house", "বাড়ি/ঘর"),
]

def character_aliases(char: dict):
    """Return registered Bengali and English spellings for reliable speaker matching."""
    aliases = list(char.get("aliases_bn") or [])
    aliases.extend([char.get("name_bn", ""), char.get("name_en", "")])
    return sorted({unicodedata.normalize("NFC", value).strip()
                   for value in aliases if value and value.strip()},
                  key=len, reverse=True)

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
    """Parse explicit speaker labels and common quoted dialogue in Bengali stories."""
    rows = []
    metadata_labels = {
        "স্থান", "সময়", "সময়", "উপস্থিত চরিত্র", "কাজ", "দৃশ্য",
        "পরিবেশ", "চরিত্রের অবস্থান", "চরিত্রের মুভমেন্ট", "চরিত্রের চলাফেরা",
        "দৃশ্যের বর্ণনা", "দৃশ্যের পরিবেশ", "ক্যামেরা", "ব্যাকগ্রাউন্ড",
        "অ্যাকশন", "মুভমেন্ট", "নির্দেশনা", "সাউন্ড ইফেক্ট", "আবহ",
        "scene", "location", "time", "characters", "action", "environment",
        "character position", "character movement", "camera", "background",
        "description", "direction", "sound effect"
    }
    generic_speakers = {"বন্ধু", "বর্ণনা", "বর্ণনাকারী", "narrator", "voiceover",
                        "voice over", "বয়ান", "বয়ান"}
    pending_speaker = None
    for source_line, raw in enumerate(story.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith(("#", "---", "—")):
            continue
        match = re.match(r"^([^:：]{1,55})[:：]\s*(.*)$", line)
        if match:
            raw_label, spoken = match.group(1).strip(), match.group(2).strip()
            label = re.sub(r"^[\s*_]+|[\s*_]+$", "", raw_label).strip()
            normalized_label = unicodedata.normalize("NFC", label)
            normalized_label = re.sub(r"[\s\-–—_]+", " ", normalized_label).strip(" .।:ঃ").casefold()
            is_scene_heading = re.fullmatch(
                r"(?:দৃশ্য|scene)\s*[-#ঃ:]?\s*\d+(?:\s*[-–—:].*)?",
                normalized_label, flags=re.IGNORECASE
            ) is not None
            metadata_prefixes = (
                "ক্যামেরা", "ব্যাকগ্রাউন্ড", "পেছনের দৃশ্য", "আশেপাশে", "চারপাশে",
                "পরিবেশ", "দৃশ্যের", "চরিত্রের অবস্থান", "চরিত্রের মুভমেন্ট",
                "চরিত্রের চলাফেরা", "মুভমেন্ট", "অ্যাকশন", "নির্দেশনা", "সাউন্ড",
                "আলো", "আবহাওয়া", "আবহাওয়া", "সময়", "সময়", "স্থান", "লোকেশন",
                "কী কী থাকবে", "যা যা থাকবে", "উপকরণ", "প্রপস"
            )
            is_metadata = (
                normalized_label in metadata_labels
                or any(normalized_label.startswith(prefix) for prefix in metadata_prefixes)
                or normalized_label in {"surroundings", "props", "camera movement", "camera angle"}
            )
            if is_metadata or is_scene_heading or not spoken:
                continue
            direct = find_character(label)
            is_generic = normalized_label in generic_speakers or re.fullmatch(
                r"বন্ধু(?:\s*[-#]?\s*\d+)?", normalized_label
            ) is not None
            rows.append({
                "speaker_label": label,
                "text": spoken,
                "voice_slot": direct["voice_slot"] if direct else "friend",
                "visual_character": direct["id"] if direct else None,
                "needs_review": direct is None and not is_generic,
                "source_line": source_line
            })
            pending_speaker = None
            continue
        quote_matches = re.findall(r"[“\"]([^”\"]{2,500})[”\"]|‘([^’]{2,500})’", line)
        if quote_matches:
            speaker = find_character(line) or pending_speaker
            if speaker:
                for first, second in quote_matches:
                    spoken = (first or second).strip()
                    if spoken:
                        rows.append({
                            "speaker_label": speaker["name_bn"],
                            "text": spoken,
                            "voice_slot": speaker["voice_slot"],
                            "visual_character": speaker["id"],
                            "needs_review": False,
                            "source_line": source_line
                        })
                pending_speaker = None
        else:
            mentioned = find_character(line)
            if mentioned and re.search(r"(বলল|বলে|বললো|বললেন|জিজ্ঞেস করল|উত্তর দিল|কইল|কইলো|কইতেছে|বলতে লাগল)", line):
                pending_speaker = mentioned
    return rows

def build_silent_lip_sync(story: str, scenes: list[dict], duration_seconds: int | None = None):
    """Create estimated, speaker-specific mouth cues without generating or requiring audio."""
    rows = [row for row in parse_dialogues(story) if row.get("text", "").strip()]
    if not rows or not scenes:
        return []
    scene_weights = [max(1, len(str(scene.get("narration", "")))) for scene in scenes]
    total_weight = sum(scene_weights)
    seconds = max(8, min(300, int(duration_seconds or max(12, total_weight // 18))))
    total_ms = seconds * 1000
    timeline_cursor = 0.0
    segments = []
    for scene, scene_weight in zip(scenes, scene_weights):
        scene_duration = total_ms * scene_weight / total_weight
        scene_start = timeline_cursor
        scene_end = scene_start + scene_duration
        scene_rows = [
            row for row in rows
            if scene.get("source_line_start", 0) <= row.get("source_line", 0) <= scene.get("source_line_end", 0)
        ]
        # Spread only this scene's spoken lines across this scene's visual duration.
        # Non-character narration and unknown speakers never animate a character mouth.
        if scene_rows:
            gap_ms = min(180.0, scene_duration * 0.025 / max(1, len(scene_rows) - 1)) if len(scene_rows) > 1 else 0.0
            available = max(1.0, scene_duration - gap_ms * (len(scene_rows) - 1))
            weights = [max(1, len(row["text"])) for row in scene_rows]
            weight_total = sum(weights)
            cursor = scene_start
            for index, (row, weight) in enumerate(zip(scene_rows, weights)):
                segment_duration = available * weight / weight_total
                start_ms = int(round(cursor))
                end_ms = int(round(min(scene_end, cursor + segment_duration)))
                visual_character = row.get("visual_character")
                segments.append({
                    "index": len(segments) + 1,
                    "speaker_label": row["speaker_label"],
                    "visual_character": visual_character,
                    "text": row["text"],
                    "emotion": infer_emotion(row["text"]),
                    "start_ms": start_ms,
                    "end_ms": max(start_ms + 1, end_ms),
                    "duration_ms": max(1, end_ms - start_ms),
                    "lip_sync": build_lip_sync(row["text"], start_ms, max(1, end_ms - start_ms)),
                    "source_line": row.get("source_line"),
                })
                cursor = end_ms + gap_ms
        timeline_cursor = scene_end
    return segments

@app.get("/", response_class=HTMLResponse)
def home():
    return (ROOT / "templates" / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Bangla 2D Cartoon Maker", "planning_version": 1, "story_parser_version": 3, "sprite_extraction_version": 1, "rig_engine_version": 2, "animation_engine_version": 1, "speech_engine_version": 1, "video_engine_version": 2, "registered_character_count": len(ALL_CHARACTERS), "features": ["character_alias_matching", "dialogue_parsing", "scene_planning", "scene_dialogue_line_mapping", "motion_planning", "green_screen_sprite_extraction", "sprite_library_zip", "skeletal_rig", "forward_kinematics", "pose_preview", "timed_skeletal_animation", "19_animation_clips", "animated_environment_previews", "svg_environment_library", "bengali_lip_sync_timeline", "mp4_storyboard_render", "animated_character_pose_sprites", "joint_attached_cutout_rig", "13_bone_character_skeleton", "artwork_mouth_shape_lip_sync", "silent_story_video_render"], "render_capabilities": {"mp4": "silent_joint_rigged_character_art_environment_and_dialogue_lip_sync", "character_art_animation": True, "joint_rig_artwork": True, "artwork_lip_sync": True, "silent_video": True, "phoneme_accurate_lip_sync": False, "sprite_part_alignment": "reference_sheet_calibrated_front_bind_pose_for_all_registered_characters"}, "limits": {"story_characters": 120000, "video_seconds": 300, "speech_utterances": 500}}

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
    # Keep consecutive dialogue lines in the same scene; splitting every
    # non-empty line created one-scene-per-dialogue timelines.
    scenes = []
    for index, block in enumerate(paragraph_blocks, start=1):
        paragraph = block["text"]
        chars = find_characters(paragraph)
        actions = detect_terms(paragraph, ACTION_RULES)
        # Bind each detected action to the character named closest before the
        # action phrase; fall back to the first mentioned character only when
        # the sentence does not identify an actor.
        for action in actions:
            variants = next((rule[0] for rule in ACTION_RULES if rule[1] == action["code"]), ())
            positions = [paragraph.lower().find(term.lower()) for term in variants
                         if paragraph.lower().find(term.lower()) >= 0]
            action_pos = min(positions) if positions else len(paragraph)
            actor_matches = []
            for character in ALL_CHARACTERS:
                for alias in character_aliases(character):
                    pos = paragraph.find(alias)
                    if pos >= 0:
                        actor_matches.append((pos, len(alias), character["id"]))
            before = [item for item in actor_matches if item[0] <= action_pos]
            selected = max(before, key=lambda item: (item[0], item[1])) if before else (
                min(actor_matches, key=lambda item: item[0]) if actor_matches else None
            )
            action["target_character"] = selected[2] if selected else (chars[0] if chars else None)
        environment = detect_terms(paragraph, ENV_RULES)
        scene_recipe = infer_scene(paragraph, [item["code"] for item in environment])
        if not environment:
            environment = [{"code": scene_recipe["environment_code"], "label_bn": scene_recipe["backdrop_bn"]}]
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
            "scene_recipe": scene_recipe,
            "dialogue_count": len(scene_dialogues),
            # A dialogue-only scene is valid: speaking is a scene action even
            # when the user did not spell out a physical movement.
            "needs_review": not chars or any(d.get("needs_review") for d in scene_dialogues)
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
        "notice": "প্রতিটি শনাক্ত action সংশ্লিষ্ট চরিত্রের সঙ্গে যুক্ত করা হয়; MP4-তে কেবল বাস্তবে cutout-rig renderer-এ সংযুক্ত action-ই চালানো হয়।"
    }


@app.post("/api/motion-plan")
def motion_plan(req: StoryRequest):
    """Return rig-independent motion timelines for the detected story scenes."""
    try:
        planned = plan_story(req)
        if not planned.get("scenes"):
            raise ValueError("গল্প থেকে কোনো দৃশ্য তৈরি হয়নি।")
        motion = build_motion_plan(planned["scenes"])
        if not isinstance(motion, dict) or not isinstance(motion.get("scenes"), list):
            raise ValueError("মুভমেন্ট ইঞ্জিন সঠিক টাইমলাইন ফেরত দেয়নি।")
        return {"summary": planned["summary"], "motion_plan": motion}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"অ্যানিমেশন টাইমলাইন তৈরি করা যায়নি: {type(exc).__name__}: {exc}") from exc


@app.get("/api/scene-library")
def scene_library_info():
    """Describe the built-in searchable scene recipe library."""
    return catalog_summary()


@app.get("/api/scene-library/search")
def scene_library_search(q: str = "", limit: int = 30):
    """Search reusable scene recipes; recipes are generated lazily, not duplicated as files."""
    return {"results": search_scenes(q, limit), "total": catalog_summary()["recipe_count"]}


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


@app.post("/api/video/render")
def render_video(req: VideoRenderRequest):
    """Persist a silent MP4 render job and return immediately."""
    story = req.story.strip()
    if not story:
        raise HTTPException(status_code=422, detail="আগে সম্পূর্ণ গল্প দিন।")
    if len(story) > 120000:
        raise HTTPException(status_code=413, detail="গল্পটি অনেক বড়; ১,২০,০০০ অক্ষরের মধ্যে দিন।")
    # A free Render instance has limited memory. Do not launch duplicate render
    # threads when the user taps the button more than once or retries after 502.
    with VIDEO_SUBMIT_LOCK:
        active = None
        with VIDEO_JOBS_LOCK:
            candidates = list(VIDEO_JOBS.items())
        for candidate_id, candidate in candidates:
            if candidate.get("status") in {"queued", "running"}:
                active = (candidate_id, candidate)
                break
        if active is None:
            for path in sorted(VIDEO_JOB_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
                candidate = _read_video_job(path.stem)
                if candidate and candidate.get("status") in {"queued", "running"}:
                    active = (path.stem, candidate)
                    break
        if active is not None:
            active_id, active_data = active
            if active_data.get("story", "").strip() == story:
                return {"job_id": active_id, "status": active_data.get("status", "queued"),
                        "status_url": f"/api/video/status/{active_id}", "reused": True}
            raise HTTPException(status_code=409,
                                detail="আগের ভিডিও রেন্ডারটি এখনও চলছে। সেটি শেষ হলে নতুন গল্পের ভিডিও শুরু করুন।")
        job_id = uuid.uuid4().hex
        data = {"status": "queued", "story": story, "duration_seconds": req.duration_seconds}
        _save_video_job(job_id, data)
        with VIDEO_JOBS_LOCK:
            VIDEO_JOBS[job_id] = data
        threading.Thread(
            target=_run_video_job,
            args=(job_id, story, req.duration_seconds),
            daemon=True,
            name=f"video-render-{job_id[:8]}"
        ).start()
    return {"job_id": job_id, "status": "queued", "status_url": f"/api/video/status/{job_id}"}

@app.get("/api/video/status/{job_id}")
def video_job_status(job_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(status_code=404, detail="রেন্ডার কাজ পাওয়া যায়নি।")
    with VIDEO_JOBS_LOCK:
        job = VIDEO_JOBS.get(job_id)
    if job is None:
        job = _read_video_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="রেন্ডার কাজের তথ্য পাওয়া যায়নি। নতুন করে রেন্ডার শুরু করুন।")
    public_job = {key: value for key, value in job.items() if key != "story"}
    return public_job


@app.get("/api/video/download/{video_id}")
def download_video(video_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", video_id):
        raise HTTPException(status_code=404, detail="ভিডিও পাওয়া যায়নি।")
    path = Path("/tmp/bangla-cartoon-renders") / f"{video_id}.mp4"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="ভিডিওটি সার্ভারে আর নেই। আবার তৈরি করুন।")
    return FileResponse(path, media_type="video/mp4", filename="bangla_cartoon_story.mp4")
