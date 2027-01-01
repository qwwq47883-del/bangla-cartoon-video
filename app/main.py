from pathlib import Path
import json, re
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Bangla 2D Cartoon Maker - Starter")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
REGISTRY = json.loads((ROOT / "characters.json").read_text(encoding="utf-8"))

class StoryRequest(BaseModel):
    story: str

def find_character(line: str):
    # Match longer names first to avoid partial-name collisions.
    all_chars = REGISTRY["main_characters"] + REGISTRY["supporting_characters"]
    for c in sorted(all_chars, key=lambda x: len(x["name_bn"]), reverse=True):
        if c["name_bn"] in line:
            return c
    return None

@app.get("/", response_class=HTMLResponse)
def home():
    return (ROOT / "templates" / "index.html").read_text(encoding="utf-8")

@app.get("/api/characters")
def characters():
    return REGISTRY

@app.post("/api/parse")
def parse_story(req: StoryRequest):
    rows = []
    for raw in req.story.splitlines():
        line = raw.strip()
        if not line:
            continue
        match = re.match(r"^([^:：]{1,35})[:：]\s*(.*)$", line)
        if not match:
            rows.append({"speaker_label":"বর্ণনা", "text":line, "voice_slot":"friend", "visual_character":None, "needs_review":True})
            continue
        label, text = match.group(1).strip(), match.group(2).strip()
        # Direct labels are preferred. Narrator/friend lines may mention a character who is speaking.
        direct = find_character(label)
        visual = direct
        if direct:
            voice = direct["voice_slot"]
        else:
            voice = "friend"
            # Example: "বন্ধু: রহিমা চাচী কইলো, ..." — infer the visible speaker.
            visual = find_character(text)
        rows.append({
            "speaker_label": label,
            "text": text,
            "voice_slot": voice,
            "visual_character": visual["id"] if visual else None,
            "needs_review": visual is None
        })
    return {"dialogues": rows, "note":"এটি প্রাথমিক নিয়মভিত্তিক পার্সার। অস্পষ্ট বর্ণনায় দৃশ্যের বক্তা হাতে ঠিক করতে হবে।"}

