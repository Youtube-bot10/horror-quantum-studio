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
RUN_START_TIME = time.time()
MAX_RUNTIME_SECONDS = int(os.getenv("MAX_RUNTIME_SECONDS", str(5 * 3600 + 10 * 60)))

def time_remaining_seconds() -> float:
    return MAX_RUNTIME_SECONDS - (time.time() - RUN_START_TIME)

def should_checkpoint_exit(buffer_seconds: int = 420) -> bool:
    """Returns True if less than buffer_seconds remain in this cloud session."""
    return time_remaining_seconds() < buffer_seconds

# ==============================================================================
# 3. MASTER VIDEO & QUALITY STANDARDS (30 FPS + CRISP GRANNY-CLEAR VISIBILITY)
# ==============================================================================
VIDEO_CONFIG = {
    "width": 1280,             # Crisp HD 16:9
    "height": 720,
    "fps": 30,                 # Upgraded smooth 30 FPS (zero blur, crisp animation)
    "target_minutes_min": 12,
    "target_minutes_max": 18,
    "min_script_words": 2100,
    "safety_mode": "SAFE-ON",
    "caption_style": "OFF",    # Clean cinema screen (no captions)
    # GRANNY-GAME STYLE VISIBILITY: Crisp, fresh rooms & characters, eerie but NEVER pitch black
    "min_brightness_luma": 58,
    "gamma_lift": 1.12,
}

# ==============================================================================
# 4. QUANTUM DIRECTOR CATALOGS (FRESH CRISP HORROR LIGHTING + CAMERA CUTS)
# ==============================================================================
ANIMATION_STYLES = {
    "ANIM-01": {
        "name": "Signature Crisp 2D Horror Webtoon",
        "desc": "Clean sharp outlines, fresh visible rooms, dramatic rim lighting, expressive channel-identity characters.",
        "palette_bias": {"sky_top": "#1c2d42", "sky_bot": "#2f4a66", "fog": "#7fa3bf", "key_light": "#ffd27d"},
    },
    "ANIM-02": {
        "name": "Granny-House Atmospheric 2D Thriller",
        "desc": "Crisp aged wooden interiors, clear corridors & doors, eerie cool-warm horror lighting, zero blur.",
        "palette_bias": {"sky_top": "#1b2833", "sky_bot": "#314957", "fog": "#7a9ca6", "key_light": "#ffbe6b"},
    },
    "ANIM-03": {
        "name": "Dark Cinematic Horror Anime",
        "desc": "Sharp expressive anime characters, rain streaks, bright moonlight highlights, clean shadow contrast.",
        "palette_bias": {"sky_top": "#1e223d", "sky_bot": "#373e66", "fog": "#828ec2", "key_light": "#ffe099"},
    },
    "ANIM-04": {
        "name": "Gothic Mystery Illustrated Cinema",
        "desc": "Crisp indigo mist, glowing warm lamp interiors, detailed haveli architecture, sharp character focus.",
        "palette_bias": {"sky_top": "#241d38", "sky_bot": "#413463", "fog": "#8e7eb5", "key_light": "#ffc578"},
    },
}

# Upgraded Granny-Style Clear Lighting: Rooms, props & faces stay crisp and readable while keeping deep dread
LIGHTING_CODES = {
    "LIGHT-01": {
        "name": "Fresh Moonlit Courtyard & Warm Lantern",
        "best_for": "Village roads, haunted havelis, forest paths",
        "ambient": "#354e69",
        "wall": "#475666",
        "floor": "#3d352e",
        "rim": "#9ac8f0",
        "practical": "#ffd07a",
        "visibility_boost": 1.10,
    },
    "LIGHT-02": {
        "name": "Stormy Crisp Teal & Lightning Flash",
        "best_for": "Rainy highways, railway stations, midnight storms",
        "ambient": "#2e4b57",
        "wall": "#3f5863",
        "floor": "#313b42",
        "rim": "#a6e6f5",
        "practical": "#ffe29c",
        "visibility_boost": 1.12,
    },
    "LIGHT-03": {
        "name": "Granny-House Warm Bulb & Aged Wood",
        "best_for": "Old houses, locked rooms, corridors, ancestral bungalows",
        "ambient": "#473b31",
        "wall": "#594c40",
        "floor": "#453429",
        "rim": "#e8b680",
        "practical": "#ffd787",
        "visibility_boost": 1.10,
    },
    "LIGHT-04": {
        "name": "Clear Twilight Indigo & Misty Lamps",
        "best_for": "Abandoned hospitals, hostels, hill-station mist",
        "ambient": "#3a3a5e",
        "wall": "#4d4c6e",
        "floor": "#36354a",
        "rim": "#b5b3eb",
        "practical": "#ffe7b3",
        "visibility_boost": 1.12,
    },
    "LIGHT-05": {
        "name": "Climax Crimson Glow & Cold Hallway",
        "best_for": "Climax reveal, haunted corridors, cursed rooms",
        "ambient": "#472c38",
        "wall": "#573b46",
        "floor": "#38262e",
        "rim": "#eb8a96",
        "practical": "#ffd18c",
        "visibility_boost": 1.12,
    },
}

CAMERA_CODES = {
    "CAM-01": "Slow creeping dolly-in with shot cuts between hero reaction and room",
    "CAM-02": "Dynamic handheld follow-cam with nervous breathing sway",
    "CAM-03": "Establishing room/location pan cutting into character close-up",
    "CAM-04": "Over-the-shoulder POV torchlight sweep cutting to tense face",
    "CAM-05": "Low-angle dramatic cut looking up at looming threat",
    "CAM-06": "Tight psychological close-up on hero's frightened eyes and sweat",
    "CAM-07": "Suspense angle showing ghost silently lurking BEHIND unaware hero",
    "CAM-08": "Rapid cross-cut confrontation between hero and ghost at scare peak",
}

SCARE_STYLES = {
    "SCARE-01": "Psychological Dread — creeping realization, behind-the-back ghost lurk, tense silence",
    "SCARE-02": "Atmospheric Escalation — eerie sounds, flickering house light, gradual ghost emergence",
    "SCARE-03": "Sudden Sting & Twist — dead silence followed by sharp cross-cut reveal and twist",
}

VOICE_CAST_PROFILES = {
    "NARRATOR_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "-4%",
        "pitch": "-1Hz",
        "audio_fx": "warm_storyteller",
        "desc": "Expressive, suspenseful female Hindi narrator who feels the fear",
    },
    "HERO_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "+0%",
        "pitch": "+2Hz",
        "audio_fx": "natural_human_room",
        "desc": "Relatable Indian male protagonist with vivid emotional reactions",
    },
    "HERO_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "+2%",
        "pitch": "+5Hz",
        "audio_fx": "natural_human_room",
        "desc": "Relatable Indian female protagonist with vivid emotional reactions",
    },
    "SIDE_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-3%",
        "pitch": "-7Hz",
        "audio_fx": "deep_local_voice",
        "desc": "Distinct deeper male supporting character",
    },
    "ELDER_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-13%",
        "pitch": "-14Hz",
        "audio_fx": "elder_gravel_reverb",
        "desc": "Grave, warning elderly male voice",
    },
    "SIDE_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "+4%",
        "pitch": "+8Hz",
        "audio_fx": "natural_human_room",
        "desc": "Higher-pitched distinct female supporting character",
    },
    "GHOST_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "-16%",
        "pitch": "-9Hz",
        "audio_fx": "chudail_layered_echo",
        "desc": "Haunting layered ghostly female entity with eerie reverse echo",
    },
    "GHOST_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-20%",
        "pitch": "-18Hz",
        "audio_fx": "spirit_deep_cavern",
        "desc": "Terrifying deep resonant male spirit voice",
    },
}

# ==============================================================================
# 5. SMART MULTI-KEY + MULTI-MODEL GEMINI ENGINE (503, 429 & JSON AUTO-REPAIR)
# ==============================================================================
def _load_all_gemini_keys() -> list[str]:
    env_names = ["GEMINI_API_KEY", "GEMINI_API_KEYS"] + [
        f"GEMINI_API_KEY_{i}" for i in range(2, 11)
    ]
    keys = []
    seen = set()
    for name in env_names:
        raw = os.getenv(name, "")
        if not raw:
            continue
        for token in re.split(r"[\s,;]+", raw):
            k = token.strip().strip('"').strip("'")
            if len(k) >= 15 and k not in seen:
                seen.add(k)
                keys.append(k)
    return keys


GEMINI_API_KEYS = _load_all_gemini_keys()
GEMINI_API_KEY = GEMINI_API_KEYS[0] if GEMINI_API_KEYS else ""

STATIC_MODEL_PRIORITY = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
    "gemini-flash-latest",
]

_KEY_POOL_INITIALIZED = False
_KEY_STATES: list[dict] = []
_NEXT_KEY_POINTER = 0
_GLOBAL_BUSY_MODELS: dict[tuple[str, str], float] = {}
_KEY_MODEL_COOLDOWN: dict[tuple[int, str, str], float] = {}


def _score_model_priority(model_id: str) -> tuple:
    m = model_id.lower()
    ver_match = re.search(r"gemini-(\d+(?:\.\d+)?)", m)
    ver = float(ver_match.group(1)) if ver_match else 1.0

    is_flash = "flash" in m and "lite" not in m
    is_lite = "lite" in m
    is_pro = "pro" in m
    is_stable = ("preview" not in m) and ("exp" not in m) and ("latest" not in m)
    is_latest = "latest" in m

    if is_flash and is_stable:
        tier = 1
    elif is_flash and is_latest:
        tier = 2
    elif is_flash:
        tier = 3
    elif is_lite and is_stable:
        tier = 4
    elif is_pro and is_stable:
        tier = 5
    elif is_pro:
        tier = 6
    elif is_lite:
        tier = 7
    else:
        tier = 8
    return (tier, -ver, len(m))


def _discover_routes_for_key(api_key: str, key_label: str) -> list[tuple[str, str]]:
    blocked_kw = (
        "embedding", "imagen", "veo", "tts", "audio", "live",
        "image", "robotics", "computer-use", "aqa", "transcribe",
        "gemma", "learnlm", "deep-research", "thinking",
    )
    discovered_models = []
    seen = set()

    try:
        r = requests.get(
            "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
            headers={"x-goog-api-key": api_key},
            timeout=25,
        )
        if r.status_code == 200:
            for item in r.json().get("models", []):
                if "generateContent" not in item.get("supportedGenerationMethods", []):
                    continue
                short = item.get("name", "").replace("models/", "").strip()
                low = short.lower()
                if not low.startswith("gemini") or any(bk in low for bk in blocked_kw):
                    continue
                if short not in seen:
                    seen.add(short)
                    discovered_models.append(short)
            discovered_models.sort(key=_score_model_priority)
            if discovered_models:
                print(
                    f"[Gemini Pool] {key_label}: Auto-detected {len(discovered_models)} live models "
                    f"(Top: {discovered_models[:5]})"
                )
    except Exception as e:
        print(f"[Gemini Pool] {key_label}: Model discovery note: {e}")

    selected = []
    if discovered_models:
        flashes = [m for m in discovered_models if "flash" in m and "lite" not in m]
        lites = [m for m in discovered_models if "lite" in m]
        pros = [m for m in discovered_models if "pro" in m]
        others = [m for m in discovered_models if m not in flashes and m not in lites and m not in pros]

        for group, limit in [(flashes, 6), (lites, 3), (pros, 3), (others, 2)]:
            for m in group[:limit]:
                if m not in selected:
                    selected.append(m)
        for reliable in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro", "gemini-flash-latest"):
            if reliable in discovered_models and reliable not in selected:
                selected.append(reliable)
    else:
        selected = list(STATIC_MODEL_PRIORITY)

    routes = [("aistudio_header", m) for m in selected[:14]]

    if api_key.startswith("AQ."):
        for m in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro"):
            routes.append(("vertex_header", m))

    return routes


def _init_key_pool() -> None:
    global _KEY_POOL_INITIALIZED, _KEY_STATES
    if _KEY_POOL_INITIALIZED:
        return

    if not GEMINI_API_KEYS:
        raise RuntimeError(
            "GEMINI_API_KEY missing! GitHub Repo -> Settings -> Secrets -> Actions mein apni API keys add karein."
        )

    print(f"[Gemini Pool] Loaded {len(GEMINI_API_KEYS)} API key(s) with smart model-skip & key-rotation!")
    _KEY_STATES = []
    for idx, k in enumerate(GEMINI_API_KEYS, start=1):
        prefix = k[:5] if len(k) >= 5 else "KEY"
        label = f"Key #{idx} ({prefix}***)"
        _KEY_STATES.append(
            {
                "label": label,
                "key": k,
                "routes": None,
                "working_route": None,
                "blocked_modes": set(),
                "cooldown_until": 0.0,
                "disabled": False,
            }
        )
    _KEY_POOL_INITIALIZED = True


def _build_request_for_route(mode: str, model_name: str, api_key: str) -> tuple[str, dict]:
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    if mode == "vertex_header":
        url = (
            f"https://aiplatform.googleapis.com/v1/publishers/google/models/"
            f"{model_name}:generateContent"
        )
    else:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent"
        )
    return url, headers


def call_gemini(
    prompt: str,
    system_instruction: str = "",
    expect_json: bool = False,
    temperature: float = 0.85,
    max_output_tokens: int = 24576,
) -> str:
    global _NEXT_KEY_POINTER
    _init_key_pool()

    effective_tokens = max(int(max_output_tokens), 24576)

    base_payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": effective_tokens,
        },
        "safetySettings": [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_ONLY_HIGH"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_ONLY_HIGH"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_ONLY_HIGH"},
        ],
    }
    if system_instruction:
        base_payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

    last_error = "No active API keys available."
    n_keys = len(_KEY_STATES)

    for cycle in range(4):
        now = time.time()

        for offset in range(n_keys):
            k_idx = (_NEXT_KEY_POINTER + offset) % n_keys
            ks = _KEY_STATES[k_idx]

            if ks["disabled"] or now < ks["cooldown_until"]:
                continue

            if ks["routes"] is None:
                ks["routes"] = _discover_routes_for_key(ks["key"], ks["label"])

            ordered_routes = []
            if ks["working_route"]:
                ordered_routes.append(ks["working_route"])
            for rt in ks["routes"]:
                if rt not in ordered_routes:
                    ordered_routes.append(rt)

            for mode, model_name in ordered_routes:
                if mode in ks["blocked_modes"]:
                    continue
                if time.time() < _GLOBAL_BUSY_MODELS.get((mode, model_name), 0.0):
                    continue
                if time.time() < _KEY_MODEL_COOLDOWN.get((k_idx, mode, model_name), 0.0):
                    continue

                url, headers = _build_request_for_route(mode, model_name, ks["key"])
                payload = json.loads(json.dumps(base_payload))
                if expect_json:
                    payload["generationConfig"]["responseMimeType"] = "application/json"

                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=180)

                    if resp.status_code == 400:
                        txt = resp.text
                        retried = False
                        if "responseMimeType" in txt:
                            payload["generationConfig"].pop("responseMimeType", None)
                            retried = True
                        if "maxOutputTokens" in txt or "max_output_tokens" in txt:
                            payload["generationConfig"]["maxOutputTokens"] = 8192
                            retried = True
                        if retried:
                            resp = requests.post(url, headers=headers, json=payload, timeout=180)

                    if resp.status_code == 200:
                        data = resp.json()
                        cands = data.get("candidates", [])
                        if cands and "content" in cands[0]:
                            parts = cands[0]["content"].get("parts", [])
                            text = "".join(p.get("text", "") for p in parts).strip()
                            if text:
                                if ks["working_route"] != (mode, model_name):
                                    print(f"[Gemini Pool] {ks['label']} locked onto LIVE working model: {model_name}")
                                ks["working_route"] = (mode, model_name)
                                _NEXT_KEY_POINTER = (k_idx + 1) % n_keys
                                return text
                        last_error = f"{ks['label']} {model_name} empty response"
                        continue

                    elif resp.status_code in (500, 503):
                        print(
                            f"[Gemini Pool] {ks['label']} model '{model_name}' busy ({resp.status_code}). "
                            f"Skipping '{model_name}' for 120s -> trying next model..."
                        )
                        _GLOBAL_BUSY_MODELS[(mode, model_name)] = time.time() + 120.0
                        if ks["working_route"] == (mode, model_name):
                            ks["working_route"] = None
                        last_error = f"{model_name} HTTP {resp.status_code}"
                        continue

                    elif resp.status_code == 429:
                        print(
                            f"[Gemini Pool] {ks['label']} hit quota/rate-limit (429) on '{model_name}'. "
                            f"Rotating to next key..."
                        )
                        _KEY_MODEL_COOLDOWN[(k_idx, mode, model_name)] = time.time() + 65.0
                        ks["cooldown_until"] = time.time() + 8.0
                        if ks["working_route"] == (mode, model_name):
                            ks["working_route"] = None
                        last_error = f"{ks['label']} 429 on {model_name}"
                        break

                    elif resp.status_code == 403:
                        print(f"[Gemini Pool] {ks['label']} HTTP 403 on {mode} ({model_name}): {resp.text[:160]}")
                        ks["blocked_modes"].add(mode)
                        last_error = f"{ks['label']} 403 ({mode})"
                        continue

                    elif resp.status_code == 401 or "API_KEY_INVALID" in resp.text:
                        print(f"[Gemini Pool] {ks['label']} is INVALID (401). Disabling key & rotating!")
                        ks["disabled"] = True
                        last_error = f"{ks['label']} invalid key"
                        break

                    else:
                        print(f"[Gemini Pool] {ks['label']} '{model_name}' ({mode}) HTTP {resp.status_code}: {resp.text[:160]}")
                        last_error = f"{ks['label']} {model_name} HTTP {resp.status_code}"
                        continue

                except requests.RequestException as e:
                    print(f"[Gemini Pool] {ks['label']} network glitch on '{model_name}': {e}. Trying next...")
                    last_error = str(e)
                    continue

            all_modes = {m for m, _ in ordered_routes}
            if all_modes and all_modes.issubset(ks["blocked_modes"]):
                ks["disabled"] = True
                print(f"[Gemini Pool] {ks['label']} blocked on all endpoints -> disabled.")

        active_keys = [ks for ks in _KEY_STATES if not ks["disabled"]]
        if not active_keys:
            break

        if cycle < 3:
            wait_sec = 20 * (cycle + 1)
            print(f"[Gemini Pool] Waiting {wait_sec}s for busy models/keys to recover (cycle {cycle + 2}/4)...")
            time.sleep(wait_sec)
            if cycle >= 1:
                _GLOBAL_BUSY_MODELS.clear()

    raise RuntimeError(f"All Gemini API keys/models failed. Last error: {last_error}")


def _local_repair_json_text(text: str) -> str:
    s = text.strip()
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
    s = re.sub(r",(\s*[}\]])", r"\1", s)
    s = re.sub(r"([}\]])(\s*\n\s*)(?=[\"{\[])", r"\1,\2", s)
    s = re.sub(r'("(?:\\.|[^"\\])*")(\s*\n\s*)(?="(?:\\.|[^"\\])*"\s*:)', r"\1,\2", s)
    s = re.sub(
        r'(\b(?:true|false|null)\b|-?\d+(?:\.\d+)?)(\s*\n\s*)(?="(?:\\.|[^"\\])*"\s*:)',
        r"\1,\2",
        s,
    )
    return s


def parse_json_safely(raw_text: str, _allow_ai_repair: bool = True) -> dict:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    candidate = cleaned[start : end + 1] if (start != -1 and end != -1 and end > start) else cleaned

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        repaired = _local_repair_json_text(candidate)
        try:
            parsed = json.loads(repaired)
            print("[JSON Repair] Fixed minor JSON comma/format issue automatically!")
            return parsed
        except json.JSONDecodeError as second_err:
            if not _allow_ai_repair:
                raise second_err

            print(f"[JSON Repair] Syntax issue ({second_err}). Running AI self-repair pass...")
            repair_prompt = (
                f"The following JSON has a syntax error ({second_err}). Fix ONLY the JSON syntax "
                "(escape inner quotes, add missing commas, close truncated brackets) while keeping ALL content. "
                "Return ONLY valid JSON.\n\n"
                f"{candidate}"
            )
            fixed_raw = call_gemini(
                prompt=repair_prompt,
                system_instruction="You are a strict JSON syntax fixer. Output ONLY valid parseable JSON.",
                expect_json=True,
                temperature=0.1,
                max_output_tokens=24576,
            )
            return parse_json_safely(fixed_raw, _allow_ai_repair=False)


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
