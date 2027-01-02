"""Fish Audio speech generation and approximate Bengali lip-sync planning.

Audio is generated one utterance at a time so each character can use a distinct
voice. The returned mouth cues are grapheme-based estimates, not phoneme-level
alignment from the speech provider.
"""
from __future__ import annotations

import io
import os
import re
import uuid
import wave
from pathlib import Path

import requests

FISH_TTS_URL = "https://api.fish.audio/v1/tts"
SAMPLE_RATE = 44100
PAUSE_MS = 180
MAX_UTTERANCES = 500
MAX_TEXT_BYTES = 65536

EMOTION_RULES = [
    (("রাগে", "রেগে", "ক্ষিপ্ত", "রাগান্বিত"), "angry"),
    (("কাঁদতে", "কেঁদে", "কান্না", "দুঃখে"), "sad"),
    (("খুশিতে", "আনন্দে", "হাসতে হাসতে"), "happy"),
    (("চিৎকার", "চেঁচিয়ে", "চেঁচিয়ে"), "shouting"),
    (("ফিসফিস", "আস্তে করে"), "whispering"),
    (("ভয়ে", "ভয়ে", "আতঙ্কে"), "scared"),
    (("অবাক", "হতবাক", "চমকে"), "surprised"),
]

def infer_emotion(text: str) -> str:
    for words, emotion in EMOTION_RULES:
        if any(word in text for word in words):
            return emotion
    return "neutral"

def fish_text(text: str, emotion: str) -> str:
    """Convert a supported emotion selection to Fish's inline direction cue."""
    clean = re.sub(r"^\s*\[(?:angry|sad|happy|shouting|whispering|scared|surprised)\]\s*", "", text, flags=re.I)
    return clean if emotion == "neutral" else f"[{emotion}] {clean}"

def _graphemes(text: str) -> list[str]:
    """Keep Bengali vowel signs with the preceding consonant for cue grouping."""
    groups: list[str] = []
    joiners = {"\u09be", "\u09bf", "\u09c0", "\u09c1", "\u09c2", "\u09c3",
               "\u09c7", "\u09c8", "\u09cb", "\u09cc", "\u09cd", "\u09f3",
               "\u09bc", "\u200c", "\u200d"}
    for char in text:
        if char.isspace() or char in "।,!?;:—-":
            groups.append(char)
        elif char in joiners and groups and not groups[-1].isspace():
            groups[-1] += char
        else:
            groups.append(char)
    return groups

def _viseme(grapheme: str) -> str:
    first = grapheme[:1]
    if first in "অআইঈউঊঋএঐওঔ":
        return "open" if first in "আঅএঐওঔ" else "round"
    if first in "মবপফভ":
        return "closed"
    if first in "উঊও":
        return "round"
    if first in "তথদধনলসশষরযজঝচছ":
        return "narrow"
    return "mid"

def build_lip_sync(text: str, start_ms: int, duration_ms: int) -> list[dict]:
    units = _graphemes(text)
    spoken = [u for u in units if not u.isspace() and u not in "।,!?;:—-"]
    if not spoken or duration_ms <= 0:
        return []
    weights = [1.0 if u in "অআইঈউঊঋএঐওঔ" else 0.8 for u in spoken]
    total = sum(weights)
    cursor = float(start_ms)
    cues = []
    for unit, weight in zip(spoken, weights):
        span = max(35, duration_ms * weight / total)
        cues.append({"start_ms": round(cursor), "end_ms": round(min(start_ms + duration_ms, cursor + span)),
                     "mouth": _viseme(unit), "grapheme": unit})
        cursor += span
    return cues

def _read_wav(data: bytes):
    with wave.open(io.BytesIO(data), "rb") as src:
        params = src.getparams()
        frames = src.readframes(src.getnframes())
    if params.nchannels != 1 or params.sampwidth != 2 or params.framerate != SAMPLE_RATE or params.comptype != "NONE":
        raise ValueError("Fish Audio-র WAV অবশ্যই 44.1 kHz, mono, 16-bit PCM হতে হবে।")
    return params, frames

def generate_story_audio(dialogues: list[dict], voice_ids: dict[str, str],
                         api_key: str | None = None, model: str = "s2.1-pro-free",
                         output_dir: str | Path = "/tmp/bangla-cartoon-audio") -> dict:
    key = (api_key or os.getenv("FISH_API_KEY", "")).strip()
    if not key:
        raise ValueError("Fish Audio API key দেওয়া হয়নি।")
    if not dialogues:
        raise ValueError("গল্পে কোনো সংলাপ পাওয়া যায়নি।")
    if len(dialogues) > MAX_UTTERANCES:
        raise ValueError(f"একবারে সর্বোচ্চ {MAX_UTTERANCES}টি সংলাপ তৈরি করা যাবে।")

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    all_frames = []
    segments = []
    timeline_ms = 0
    for index, row in enumerate(dialogues):
        text = str(row.get("text", "")).strip()
        if not text:
            continue
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            raise ValueError(f"{index + 1} নম্বর সংলাপটি Fish Audio-র সীমার চেয়ে বড়।")
        slot = str(row.get("voice_slot") or "friend")
        voice_id = str(voice_ids.get(slot, "")).strip()
        # Supporting characters and narration can reuse Faisal's approved voice
        # when a separate Friend/Narrator voice has not been configured.
        if not voice_id and slot == "friend":
            voice_id = str(voice_ids.get("faisal", "")).strip()
        if not voice_id:
            slot_names = {"yamin": "ইয়ামিন", "faisal": "ফয়সল", "sharmin": "শারমিন", "friend": "অন্য চরিত্র/বর্ণনা"}
            raise ValueError(
                f"{row.get('speaker_label', slot)}-এর জন্য {slot_names.get(slot, slot)} Voice ID পাওয়া যায়নি। "
                "ভয়েস সেটিংসে প্রয়োজনীয় Voice ID দিন। অন্য চরিত্রের আলাদা ID না থাকলে ফয়সলের Voice ID ব্যবহার হবে।"
            )
        emotion = infer_emotion(text)
        payload = {"text": fish_text(text, emotion), "reference_id": voice_id,
                   "format": "wav", "sample_rate": SAMPLE_RATE}
        try:
            response = requests.post(
                FISH_TTS_URL,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                         "model": model},
                json=payload, timeout=(15, 180)
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"{index + 1} নম্বর সংলাপের অডিও সংযোগ ব্যর্থ: {exc}") from exc
        if not response.ok:
            detail = response.text[:500]
            raise RuntimeError(f"Fish Audio {response.status_code}: {detail}")
        try:
            _, frames = _read_wav(response.content)
        except (wave.Error, EOFError, ValueError) as exc:
            raise RuntimeError(f"{index + 1} নম্বর সংলাপের WAV পড়া যায়নি: {exc}") from exc

        duration_ms = round(len(frames) / (SAMPLE_RATE * 2) * 1000)
        if duration_ms <= 0:
            continue
        start_ms = timeline_ms
        end_ms = start_ms + duration_ms
        segments.append({
            "index": index + 1, "speaker_label": row.get("speaker_label", slot),
            "voice_slot": slot, "visual_character": row.get("visual_character"), "text": text, "emotion": emotion,
            "start_ms": start_ms, "end_ms": end_ms, "duration_ms": duration_ms,
            "source_line": row.get("source_line"),
            "lip_sync": build_lip_sync(text, start_ms, duration_ms),
        })
        all_frames.append(frames)
        timeline_ms = end_ms
        if index != len(dialogues) - 1:
            silence_frames = int(SAMPLE_RATE * 2 * PAUSE_MS / 1000)
            all_frames.append(b"\x00" * silence_frames)
            timeline_ms += PAUSE_MS

    if not segments:
        raise ValueError("শোনানোর মতো কোনো লেখা পাওয়া যায়নি।")
    audio_id = uuid.uuid4().hex
    audio_path = output / f"{audio_id}.wav"
    with wave.open(str(audio_path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        for frames in all_frames:
            target.writeframesraw(frames)
    return {
        "audio_id": audio_id, "audio_url": f"/api/speech/audio/{audio_id}",
        "duration_ms": timeline_ms, "segment_count": len(segments),
        "segments": segments, "model": model,
        "lip_sync_note": "মুখের cue বাংলা অক্ষরভিত্তিক আনুমানিক; প্রকৃত phoneme alignment নয়।",
        "audio_path": str(audio_path),
    }
