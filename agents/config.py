import os
import json
import time
import re
import requests
from pathlib import Path
from datetime import datetime, timezone

# ==============================================================================
# 1. PATHS & WORKSPACE DIRECTORY STRUCTURE
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
WORK_DIR = BASE_DIR / "workspace"
ASSETS_DIR = WORK_DIR / "assets"
AUDIO_DIR = WORK_DIR / "audio"
FRAMES_DIR = WORK_DIR / "frames"
SCENES_DIR = WORK_DIR / "scenes"
OUTPUT_DIR = WORK_DIR / "output"

for _d in [STATE_DIR, WORK_DIR, ASSETS_DIR, AUDIO_DIR, FRAMES_DIR, SCENES_DIR, OUTPUT_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

STORY_MEMORY_FILE = STATE_DIR / "story_memory.json"
PROJECT_STATE_FILE = STATE_DIR / "project_state.json"

# ==============================================================================
# 2. MULTI-DAY CLOUD EXECUTION & CHECKPOINT SAFETY TIMER
# ==============================================================================
# GitHub Actions max limit is 6 hours. We stop safely at 5 hours 10 minutes,
# save progress, and resume automatically on the next scheduled run.
RUN_START_TIME = time.time()
MAX_RUNTIME_SECONDS = int(os.getenv("MAX_RUNTIME_SECONDS", str(5 * 3600 + 10 * 60)))

def time_remaining_seconds() -> float:
    return MAX_RUNTIME_SECONDS - (time.time() - RUN_START_TIME)

def should_checkpoint_exit(buffer_seconds: int = 420) -> bool:
    """Returns True if less than buffer_seconds remain in this cloud session."""
    return time_remaining_seconds() < buffer_seconds

# ==============================================================================
# 3. MASTER VIDEO & QUALITY STANDARDS (LONG-FORM + BRIGHTNESS FLOOR)
# ==============================================================================
VIDEO_CONFIG = {
    "width": 1280,             # Crisp HD 16:9 (fast & smooth 24fps procedural render on CPU)
    "height": 720,
    "fps": 24,                 # True cinema 24 FPS frame-by-frame animation (no static slideshow)
    "target_minutes_min": 12,  # Minimum long-form duration
    "target_minutes_max": 18,  # Ideal retention sweet-spot (12-18+ minutes)
    "min_script_words": 2000,  # ~14-16 minutes at natural suspenseful Hindi pacing
    "safety_mode": "SAFE-ON",  # Advertiser-friendly monetization lock
    "caption_style": "CAP-01", # Clean cinematic readable Hindi subtitles with active highlight
    # VISIBILITY GUARANTEE: Prevents pitch-black unwatchable horror scenes
    "min_brightness_luma": 36, # Never let average frame brightness fall below 36/255
    "gamma_lift": 1.18,        # Subtle shadow detail recovery so faces & background stay clear
}

# ==============================================================================
# 4. QUANTUM DIRECTOR CATALOGS (AI AUTO-PICKS BEST FIT PER STORY)
# ==============================================================================
ANIMATION_STYLES = {
    "ANIM-01": {
        "name": "Dark Stylized 3D Atmospheric",
        "desc": "Volumetric moonlight, glowing warm lantern rim-light, layered depth shadows, expressive characters.",
        "palette_bias": {"sky_top": "#0e1a2b", "sky_bot": "#1f3347", "fog": "#4d6b82", "key_light": "#ffb347"},
    },
    "ANIM-02": {
        "name": "2.5D Motion Comic Noir",
        "desc": "Crisp ink outlines, dramatic high-contrast warm torchlight vs deep teal shadows, bold graphic silhouette.",
        "palette_bias": {"sky_top": "#0b1922", "sky_bot": "#1c3b47", "fog": "#3f6973", "key_light": "#ff9e3d"},
    },
    "ANIM-03": {
        "name": "Dark Cinematic Horror Anime",
        "desc": "Expressive anime eyes, atmospheric rain streaks, glowing reflections, dramatic suspense framing.",
        "palette_bias": {"sky_top": "#121526", "sky_bot": "#262b4a", "fog": "#57628a", "key_light": "#ffd27f"},
    },
    "ANIM-04": {
        "name": "Gothic Handcrafted Mystery",
        "desc": "Uncanny deep-indigo mist, warm hearth/diya glow, twisted architecture, eerie storybook depth.",
        "palette_bias": {"sky_top": "#151124", "sky_bot": "#2d2244", "fog": "#625380", "key_light": "#ffaa55"},
    },
}

LIGHTING_CODES = {
    "LIGHT-01": {
        "name": "Moonlit Mist & Warm Lantern",
        "best_for": "Village roads, haunted havelis, forest paths",
        "ambient": "#22364d",
        "rim": "#6fa3d4",
        "practical": "#ffb44c",
        "visibility_boost": 1.15,
    },
    "LIGHT-02": {
        "name": "Stormy Electric Teal & Flash",
        "best_for": "Rainy highways, railway stations, midnight storms",
        "ambient": "#1c333d",
        "rim": "#7fd4e6",
        "practical": "#ffd88a",
        "visibility_boost": 1.18,
    },
    "LIGHT-03": {
        "name": "Warm Old Lamp & Creeping Shadow",
        "best_for": "Old dak-bungalows, ancestral homes, locked rooms",
        "ambient": "#2c221d",
        "rim": "#d99252",
        "practical": "#ffc066",
        "visibility_boost": 1.20,
    },
    "LIGHT-04": {
        "name": "Eerie Foggy Twilight Indigo",
        "best_for": "Graveyards, abandoned hospitals, hill-station mist",
        "ambient": "#252442",
        "rim": "#8c89c9",
        "practical": "#ffe0a3",
        "visibility_boost": 1.16,
    },
    "LIGHT-05": {
        "name": "Crimson Warning & Cold Hallway",
        "best_for": "Climax reveal, haunted corridors, cursed shrines",
        "ambient": "#2e1a24",
        "rim": "#d45d6a",
        "practical": "#ffbe73",
        "visibility_boost": 1.18,
    },
}

CAMERA_CODES = {
    "CAM-01": "Slow creeping dolly-in tracking shot toward subject",
    "CAM-02": "Handheld nervous shoulder follow-cam with subtle breathing sway",
    "CAM-03": "Wide establishing parallax pan revealing haunted architecture",
    "CAM-04": "Over-the-shoulder POV shot with swaying lantern/torch beam",
    "CAM-05": "Low-angle towering shot looking up at threat or mansion",
    "CAM-06": "Tight psychological close-up on hero's reacting face and eyes",
    "CAM-07": "Dutch-tilt disorienting suspense angle as paranormal event starts",
    "CAM-08": "Rapid whip-pan / sudden impact shake for scare peak",
}

SCARE_STYLES = {
    "SCARE-01": "Psychological Dread — slow silence, creeping realization, subtle movement in background",
    "SCARE-02": "Atmospheric Escalation — eerie sound cues, flickering light, gradual ghost emergence",
    "SCARE-03": "Sudden Sting & Twist — dead silence followed by sharp visual/audio jolt and plot reveal",
}

VOICE_CAST_PROFILES = {
    # Female Narrator (Attractive, mysterious, expressive Hindi storyteller)
    "NARRATOR_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "-6%",
        "pitch": "-2Hz",
        "audio_fx": "warm_storyteller",
        "desc": "Engaging, clear, suspenseful female Hindi narrator",
    },
    # Relatable Young Male Hero (e.g. Manoj)
    "HERO_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "+0%",
        "pitch": "+2Hz",
        "audio_fx": "natural_human_room",
        "desc": "Young relatable Indian male protagonist",
    },
    # Relatable Young Female Hero
    "HERO_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "+2%",
        "pitch": "+5Hz",
        "audio_fx": "natural_human_room",
        "desc": "Young relatable Indian female protagonist",
    },
    # Secondary Male (Friend/Driver/Local e.g. Shyam)
    "SIDE_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-4%",
        "pitch": "-7Hz",
        "audio_fx": "deep_local_voice",
        "desc": "Distinct deeper male supporting character",
    },
    # Elder / Watchman / Tantrik / Villager
    "ELDER_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-14%",
        "pitch": "-14Hz",
        "audio_fx": "elder_gravel_reverb",
        "desc": "Slow, grave, warning elderly male voice",
    },
    # Female Supporting Character
    "SIDE_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "+4%",
        "pitch": "+8Hz",
        "audio_fx": "natural_human_room",
        "desc": "Higher-pitched distinct female supporting character",
    },
    # Female Ghost / Chudail (Layered Whisper + Reverse Ghost Echo)
    "GHOST_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "-18%",
        "pitch": "-9Hz",
        "audio_fx": "chudail_layered_echo",
        "desc": "Haunting layered ghostly female entity with eerie echo",
    },
    # Male Ghost / Spirit (Deep Cavernous Layered Echo)
    "GHOST_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-22%",
        "pitch": "-18Hz",
        "audio_fx": "spirit_deep_cavern",
        "desc": "Terrifying deep resonant male spirit voice",
    },
}

# ==============================================================================
# 5. GEMINI FREE API ENGINE (AUTO-FALLBACK TO PREVENT 404 & QUOTA CRASHES)
# ==============================================================================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# Ordered fallback chain so a retired/busy model NEVER crashes the pipeline
GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
    "gemini-2.5-flash-lite",
]

def call_gemini(
    prompt: str,
    system_instruction: str = "",
    expect_json: bool = False,
    temperature: float = 0.85,
    max_output_tokens: int = 8192,
) -> str:
    """
    Bulletproof REST caller for Google Gemini Free API with automatic
    model fallback, exponential backoff on 429/503, and JSON cleanup.
    """
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY missing! GitHub Repo -> Settings -> Secrets -> Actions mein GEMINI_API_KEY add karein."
        )

    last_error = None
    for model_name in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
            },
            # Safe horror storytelling without false-positive creative blocks
            "safetySettings": [
                {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_ONLY_HIGH"},
                {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_ONLY_HIGH"},
                {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
                {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_ONLY_HIGH"},
            ],
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if expect_json:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        for attempt in range(3):
            try:
                resp = requests.post(url, json=payload, timeout=180)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates and "content" in candidates[0]:
                        parts = candidates[0]["content"].get("parts", [])
                        text = "".join(p.get("text", "") for p in parts).strip()
                        if text:
                            return text
                    last_error = f"{model_name} returned empty content: {data}"
                    break
                elif resp.status_code in (429, 500, 503):
                    wait = (attempt + 1) * 12
                    print(f"[Gemini] {model_name} busy ({resp.status_code}). Retrying in {wait}s...")
                    time.sleep(wait)
                    last_error = f"{model_name} HTTP {resp.status_code}: {resp.text[:250]}"
                elif resp.status_code == 404:
                    print(f"[Gemini] {model_name} not available (404). Switching to fallback model...")
                    last_error = f"{model_name} 404"
                    break
                else:
                    last_error = f"{model_name} HTTP {resp.status_code}: {resp.text[:300]}"
                    break
            except requests.RequestException as e:
                wait = (attempt + 1) * 8
                print(f"[Gemini] Network glitch on {model_name}: {e}. Retrying in {wait}s...")
                time.sleep(wait)
                last_error = str(e)

    raise RuntimeError(f"All Gemini models failed. Last error: {last_error}")


def parse_json_safely(raw_text: str) -> dict:
    """Extracts and parses valid JSON even if wrapped in markdown fences."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Attempt to locate outermost JSON object
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


# ==============================================================================
# 6. MEMORY & PROJECT STATE HELPERS
# ==============================================================================
def load_story_memory() -> dict:
    if STORY_MEMORY_FILE.exists():
        try:
            return json.loads(STORY_MEMORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "used_titles": [],
        "used_locations": [],
        "used_ghost_concepts": [],
        "used_twists": [],
        "used_true_story_keys": [],
        "last_true_story_date": None,
        "episodes_completed": 0,
    }


def save_story_memory(memory: dict) -> None:
    STORY_MEMORY_FILE.write_text(
        json.dumps(memory, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_project_state() -> dict:
    if PROJECT_STATE_FILE.exists():
        try:
            return json.loads(PROJECT_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "episode_id": None,
        "stage": "NEW",
        "created_at": None,
        "completed_scenes": [],
        "audit_attempts": 0,
    }


def save_project_state(state: dict) -> None:
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    PROJECT_STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )
