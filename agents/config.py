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
    "caption_style": "OFF",    # Clean full-screen cinema look (no on-screen captions)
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
    "NARRATOR_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "-6%",
        "pitch": "-2Hz",
        "audio_fx": "warm_storyteller",
        "desc": "Engaging, clear, suspenseful female Hindi narrator",
    },
    "HERO_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "+0%",
        "pitch": "+2Hz",
        "audio_fx": "natural_human_room",
        "desc": "Young relatable Indian male protagonist",
    },
    "HERO_FEMALE": {
        "edge_voice": "hi-IN-SwaraNeural",
        "rate": "+2%",
        "pitch": "+5Hz",
        "audio_fx": "natural_human_room",
        "desc": "Young relatable Indian female protagonist",
    },
    "SIDE_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-4%",
        "pitch": "-7Hz",
        "audio_fx": "deep_local_voice",
        "desc": "Distinct deeper male supporting character",
    },
    "ELDER_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-14%",
        "pitch": "-14Hz",
        "audio_fx": "elder_gravel_reverb",
        "desc": "Slow, grave, warning elderly male voice",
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
        "rate": "-18%",
        "pitch": "-9Hz",
        "audio_fx": "chudail_layered_echo",
        "desc": "Haunting layered ghostly female entity with eerie echo",
    },
    "GHOST_MALE": {
        "edge_voice": "hi-IN-MadhurNeural",
        "rate": "-22%",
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
    """
    Bulletproof multi-key + multi-model Gemini REST caller:
    - Uses high maxOutputTokens (24576+) so long Hindi JSON responses never truncate.
    - Auto-skips overloaded (503/500) models and rotates keys on 429.
    """
    global _NEXT_KEY_POINTER
    _init_key_pool()

    # Guarantee generous token budget so thinking + large Devanagari JSON never gets cut off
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

                    # Handle older models with lower maxOutputTokens cap or strict mime rejection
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
    """Repairs common LLM JSON issues: trailing commas, missing commas, raw control chars."""
    s = text.strip()
    # Remove illegal control chars (keep \t, \n, \r)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
    # Remove trailing commas before } or ]
    s = re.sub(r",(\s*[}\]])", r"\1", s)
    # Insert missing comma between } or ] and next line's object/array/key
    s = re.sub(r"([}\]])(\s*\n\s*)(?=[\"{\[])", r"\1,\2", s)
    # Insert missing comma after a quoted value when next line starts a "key": pair
    s = re.sub(r'("(?:\\.|[^"\\])*")(\s*\n\s*)(?="(?:\\.|[^"\\])*"\s*:)', r"\1,\2", s)
    # Insert missing comma after number/bool/null when next line starts a "key": pair
    s = re.sub(
        r'(\b(?:true|false|null)\b|-?\d+(?:\.\d+)?)(\s*\n\s*)(?="(?:\\.|[^"\\])*"\s*:)',
        r"\1,\2",
        s,
    )
    return s


def parse_json_safely(raw_text: str, _allow_ai_repair: bool = True) -> dict:
    """
    Bulletproof JSON parser with 3-tier recovery:
    1) Direct parse
    2) Local syntax repair (missing/trailing commas, control chars)
    3) Automatic Gemini self-repair pass if still malformed (never crashes on a single comma!)
    """
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # Narrow down to outermost JSON object if wrapped in commentary
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    candidate = cleaned[start : end + 1] if (start != -1 and end != -1 and end > start) else cleaned

    # Tier 1: Direct parse
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as first_err:
        # Tier 2: Local deterministic syntax repair
        repaired = _local_repair_json_text(candidate)
        try:
            parsed = json.loads(repaired)
            print("[JSON Repair] Fixed minor JSON comma/format issue automatically!")
            return parsed
        except json.JSONDecodeError as second_err:
            if not _allow_ai_repair:
                raise second_err

            # Tier 3: Ask Gemini to repair ONLY the JSON syntax error
            print(f"[JSON Repair] Syntax issue ({second_err}). Running AI self-repair pass...")
            repair_prompt = (
                "The following JSON has a syntax error ("
                f"{second_err}). Fix ONLY the JSON syntax (escape any inner double quotes inside Hindi strings, "
                "add missing commas, close any truncated object/array) while preserving ALL content and keys. "
                "Return ONLY valid JSON and nothing else.\n\n"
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
