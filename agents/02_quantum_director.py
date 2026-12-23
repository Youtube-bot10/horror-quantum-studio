import json
import random
import time
from agents.config import (
    WORK_DIR,
    VIDEO_CONFIG,
    ANIMATION_STYLES,
    LIGHTING_CODES,
    CAMERA_CODES,
    SCARE_STYLES,
    load_story_memory,
    call_gemini,
    parse_json_safely,
)

# Controlled editing variations so NO two consecutive videos feel edited the same way
EDITING_STYLES = [
    {
        "code": "EDIT-CINEMA-SLOWBURN",
        "name": "Cinematic Slow-Burn Dread",
        "transition": "crossfade",
        "cut_rhythm": "smooth_atmospheric",
        "vignette_strength": 0.38,
        "film_grain": 0.12,
    },
    {
        "code": "EDIT-PSYCH-PULSE",
        "name": "Psychological Heartbeat Thriller",
        "transition": "dark_dip_fast",
        "cut_rhythm": "tension_escalating",
        "vignette_strength": 0.42,
        "film_grain": 0.16,
    },
    {
        "code": "EDIT-NOIR-GRAPHIC",
        "name": "Noir Mystery Graphic Cuts",
        "transition": "flash_shadow_wipe",
        "cut_rhythm": "sharp_dramatic",
        "vignette_strength": 0.35,
        "film_grain": 0.10,
    },
    {
        "code": "EDIT-DOCU-TRUECASE",
        "name": "Investigative True-Case Dossier",
        "transition": "subtle_flicker_fade",
        "cut_rhythm": "documentary_suspense",
        "vignette_strength": 0.36,
        "film_grain": 0.18,
    },
]

ALLOWED_ENVIRONMENTS = [
    "misty_village_road",
    "haunted_haveli_exterior",
    "dark_corridor_interior",
    "old_room_lantern",
    "foggy_forest_banyan",
    "lonely_railway_station",
    "abandoned_courtyard_well",
    "stormy_highway_night",
]

ALLOWED_HERO_ACTIONS = [
    "walking_cautiously",
    "standing_sweeping_light",
    "looking_back_shocked",
    "talking_nervously",
    "freezing_in_fear",
    "running_away",
    "investigating_clue",
]

ALLOWED_GHOST_ACTIONS = [
    "hidden",
    "distant_lurking_mist",
    "peeking_from_window_or_pillar",
    "slow_gliding_closer",
    "sudden_flicker_manifest",
    "speaking_ominously",
]

ALLOWED_SFX = [
    "wind_howl",
    "night_crickets",
    "rain_storm",
    "thunder_distant",
    "heartbeat_slow",
    "heartbeat_fast",
    "footsteps_gravel",
    "creaking_door",
    "eerie_anklets",
    "whisper_ghost",
    "dead_silence_drop",
    "scare_sting_riser",
    "clock_ticking",
]


def create_quantum_direction_plan() -> dict:
    script_path = WORK_DIR / "01b_final_script.json"
    if not script_path.exists():
        raise FileNotFoundError("01b_final_script.json missing! Run 01b_script_doctor.py first.")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    memory = load_story_memory()
    ep_num = int(memory.get("episodes_completed", 0))

    if script.get("is_true_story"):
        chosen_editing = EDITING_STYLES[3]
    else:
        chosen_editing = EDITING_STYLES[ep_num % 3]

    scene_digest = []
    for sc in script["scenes"]:
        sample_lines = " | ".join(d["text"][:80] for d in sc["dialogues"][:2])
        scene_digest.append(
            {
                "scene_id": sc["scene_id"],
                "act": sc.get("act", 1),
                "scene_title": sc.get("scene_title", ""),
                "location_detail": sc.get("location_detail", ""),
                "visual_action_summary": sc.get("visual_action_summary", ""),
                "ghost_present": sc.get("ghost_present", False),
                "ghost_visibility": sc.get("ghost_visibility", "none"),
                "emotion_intensity": sc.get("emotion_intensity", 5),
                "dialogue_preview": sample_lines,
            }
        )

    prompt = f"""
Tum ek Quantum Film Director, Cinematographer, Colorist aur Sound Designer ho.
Video render hone se PEHLE tumhe is poori horror film ka COMPLETE DIRECTION BLUEPRINT banana hai.

EPISODE INFO:
- TITLE: {script['title_hindi']}
- TARGET LENGTH: {script.get('estimated_minutes', 15)} minutes (Long-Form)
- TRUE STORY: {script.get('is_true_story', False)}
- LOCATION: {script['setting_location']}
- WEATHER: {script['era_and_weather']}
- HERO DNA: {json.dumps(script['hero_dna'], ensure_ascii=False)}
- GHOST DNA (MUST REMAIN 100% CONSISTENT ACROSS ALL SCENES): {json.dumps(script['ghost_dna'], ensure_ascii=False)}

AVAILABLE CODES TO CHOOSE FROM:
- ANIMATION STYLES: {list(ANIMATION_STYLES.keys())} -> {json.dumps({k: v['name'] for k, v in ANIMATION_STYLES.items()})}
- LIGHTING CODES: {json.dumps({k: v['name'] + ' (' + v['best_for'] + ')' for k, v in LIGHTING_CODES.items()})}
- CAMERA CODES: {json.dumps(CAMERA_CODES)}
- SCARE STYLES: {json.dumps(SCARE_STYLES)}
- ALLOWED ENVIRONMENTS: {ALLOWED_ENVIRONMENTS}
- ALLOWED HERO ACTIONS: {ALLOWED_HERO_ACTIONS}
- ALLOWED GHOST ACTIONS: {ALLOWED_GHOST_ACTIONS}
- ALLOWED SFX CUES: {ALLOWED_SFX}

CRITICAL VISUAL & PSYCHOLOGY RULES:
1. SCREEN VISIBILITY LOCK: Screen kabhi bhi pitch-black nahi honi chahiye! Har scene mein clear moonlight/lantern/lamp rim lighting aur atmospheric contrast rakho taaki hero ka chehra, background aur dar saaf dikhe.
2. GHOST CONSISTENCY LOCK: `visual_dna_lock.ghost` ke exact hex colors, silhouette type aur glowing eye color fix karo — pure video mein wahi ek bhoot rahega.
3. REAL ANIMATED MOTION (NO SLIDESHOW): Har scene mein camera motion (`CAM-01..08`), weather motion, hero action, aur lighting flicker specify karo.
4. DYNAMIC AUDIO PSYCHOLOGY: Har scene ka BGM mood aur SFX alag ho — peak dar se theek pehle `dead_silence_drop` ya `heartbeat_fast` ka use karo.
5. LOCKED STANDARDS: `SAFETY: SAFE-ON`, `CAPTIONS: OFF`. Do NOT use unescaped double quotes inside JSON string values.

ALL SCENES TO DIRECT:
{json.dumps(scene_digest, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "master_config": {{
    "TITLE": "{script['title_hindi']}",
    "LENGTH": "{max(12, int(round(script.get('estimated_minutes', 15))))} min+",
    "ANIMATION_STYLE": "ANIM-01 | ANIM-02 | ANIM-03 | ANIM-04",
    "PRIMARY_LIGHTING": "LIGHT-01..05",
    "SCARE_STYLE": "SCARE-01 | SCARE-02 | SCARE-03",
    "HOOK_STRATEGY": "Short hook strategy",
    "ENDING_STRATEGY": "Short ending strategy",
    "SAFETY": "SAFE-ON",
    "CAPTIONS": "OFF",
    "DIRECTOR_RATIONALE": "Short rationale"
  }},
  "visual_dna_lock": {{
    "hero": {{
      "gender": "male | female",
      "skin_hex": "#c89068",
      "hair_hex": "#16161d",
      "shirt_hex": "#4a5d4e",
      "scarf_or_jacket_hex": "#735843",
      "pants_hex": "#2b2f38",
      "prop_type": "lantern | flashlight | umbrella",
      "prop_glow_hex": "#ffb84d"
    }},
    "ghost": {{
      "silhouette_type": "tall_saree_woman | hunched_shadow_spirit | floating_mist_figure | hollow_eyed_watcher",
      "garment_hex": "#cad4de",
      "aura_hex": "#7fb8d4",
      "eye_glow_hex": "#e8fbff",
      "hair_style": "long_flowing | wispy_smoke | hooded_cloak"
    }}
  }},
  "scene_directions": [
    {{
      "scene_id": 1,
      "environment": "one of ALLOWED_ENVIRONMENTS",
      "lighting_code": "LIGHT-01..05",
      "camera_code": "CAM-01..08",
      "hero_action": "one of ALLOWED_HERO_ACTIONS",
      "ghost_action": "one of ALLOWED_GHOST_ACTIONS",
      "weather_fx": "mist | heavy_rain | drizzle_lightning | floating_dust | wind_leaves",
      "lantern_flicker": 0.35,
      "min_brightness_boost": 1.18,
      "bgm_mood": "eerie_drone | tense_strings | deep_silence_build | chase_pulse | tragic_haunting | climax_dread",
      "bgm_volume_db": -16,
      "sfx_cues": ["night_crickets", "footsteps_gravel"],
      "scare_peak_at_percent": 0.0
    }}
  ]
}}
"""

    print("[02_QuantumDirector] Designing master cinematography, lighting, sound & Ghost-DNA lock...")
    plan = None
    last_err = None
    for attempt in range(3):
        try:
            raw = call_gemini(
                prompt=prompt,
                system_instruction="You are a master film director and sound designer. Output strictly valid JSON covering ALL scene_ids.",
                expect_json=True,
                temperature=0.55,
                max_output_tokens=24576,
            )
            plan = parse_json_safely(raw)
            if isinstance(plan, dict) and plan.get("scene_directions"):
                break
        except Exception as e:
            last_err = e
            print(f"[02_QuantumDirector] Attempt {attempt + 1}/3 failed ({e}). Retrying...")
            time.sleep(5)

    if not plan:
        raise RuntimeError(f"02_QuantumDirector failed after 3 attempts: {last_err}")

    mc = plan.setdefault("master_config", {})
    if mc.get("ANIMATION_STYLE") not in ANIMATION_STYLES:
        mc["ANIMATION_STYLE"] = "ANIM-01"
    if mc.get("SCARE_STYLE") not in SCARE_STYLES:
        mc["SCARE_STYLE"] = "SCARE-02"
    mc["SAFETY"] = "SAFE-ON"
    mc["CAPTIONS"] = "OFF"
    mc["EDITING_STYLE"] = chosen_editing

    plan.setdefault(
        "visual_dna_lock",
        {
            "hero": {
                "gender": "male",
                "skin_hex": "#c89068",
                "hair_hex": "#16161d",
                "shirt_hex": "#4a5d4e",
                "scarf_or_jacket_hex": "#735843",
                "pants_hex": "#2b2f38",
                "prop_type": "lantern",
                "prop_glow_hex": "#ffb84d",
            },
            "ghost": {
                "silhouette_type": "tall_saree_woman",
                "garment_hex": "#cad4de",
                "aura_hex": "#7fb8d4",
                "eye_glow_hex": "#e8fbff",
                "hair_style": "long_flowing",
            },
        },
    )

    dir_map = {int(d["scene_id"]): d for d in plan.get("scene_directions", []) if "scene_id" in d}
    normalized_dirs = []
    for sc in script["scenes"]:
        sid = sc["scene_id"]
        d = dir_map.get(sid, {})
        env = d.get("environment") if d.get("environment") in ALLOWED_ENVIRONMENTS else random.choice(ALLOWED_ENVIRONMENTS[:4])
        light = d.get("lighting_code") if d.get("lighting_code") in LIGHTING_CODES else mc.get("PRIMARY_LIGHTING", "LIGHT-01")
        if light not in LIGHTING_CODES:
            light = "LIGHT-01"
        cam = d.get("camera_code") if d.get("camera_code") in CAMERA_CODES else f"CAM-0{((sid - 1) % 7) + 1}"
        h_act = d.get("hero_action") if d.get("hero_action") in ALLOWED_HERO_ACTIONS else "walking_cautiously"
        g_act = d.get("ghost_action") if d.get("ghost_action") in ALLOWED_GHOST_ACTIONS else (
            "distant_lurking_mist" if sc.get("ghost_present") else "hidden"
        )
        sfx_list = [s for s in d.get("sfx_cues", ["wind_howl"]) if s in ALLOWED_SFX] or ["wind_howl"]

        normalized_dirs.append(
            {
                "scene_id": sid,
                "environment": env,
                "lighting_code": light,
                "camera_code": cam,
                "hero_action": h_act,
                "ghost_action": g_act,
                "weather_fx": d.get("weather_fx", "mist"),
                "lantern_flicker": float(d.get("lantern_flicker", 0.3)),
                "min_brightness_boost": max(1.12, min(1.35, float(d.get("min_brightness_boost", 1.18)))),
                "bgm_mood": d.get("bgm_mood", "eerie_drone"),
                "bgm_volume_db": float(d.get("bgm_volume_db", -16)),
                "sfx_cues": sfx_list,
                "scare_peak_at_percent": float(d.get("scare_peak_at_percent", 0.0)),
            }
        )

    plan["scene_directions"] = normalized_dirs

    out_path = WORK_DIR / "02_direction_plan.json"
    out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[02_QuantumDirector] Direction Locked -> Style={mc['ANIMATION_STYLE']}, "
        f"Scare={mc['SCARE_STYLE']}, Edit={chosen_editing['code']}, Scenes={len(normalized_dirs)}"
    )
    return plan


if __name__ == "__main__":
    create_quantum_direction_plan()
