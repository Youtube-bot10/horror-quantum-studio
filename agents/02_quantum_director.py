import json
import random
import time
from agents.config import (
    WORK_DIR,
    ANIMATION_STYLES,
    LIGHTING_CODES,
    CAMERA_CODES,
    SCARE_STYLES,
    load_story_memory,
    call_gemini,
    parse_json_safely,
)

EDITING_STYLES = [
    {
        "code": "EDIT-CINEMA-SLOWBURN",
        "name": "Cinematic Slow-Burn Dread",
        "transition": "crossfade",
        "cut_rhythm": "smooth_atmospheric",
    },
    {
        "code": "EDIT-PSYCH-PULSE",
        "name": "Psychological Heartbeat Thriller",
        "transition": "dark_dip_fast",
        "cut_rhythm": "tension_escalating",
    },
    {
        "code": "EDIT-NOIR-GRAPHIC",
        "name": "Granny-House Crisp Mystery Cuts",
        "transition": "sharp_suspense_cut",
        "cut_rhythm": "sharp_dramatic",
    },
    {
        "code": "EDIT-DOCU-TRUECASE",
        "name": "Investigative True-Case Cinema",
        "transition": "subtle_flicker_fade",
        "cut_rhythm": "documentary_suspense",
    },
]

ALLOWED_ENVIRONMENTS = [
    "granny_wooden_hallway",
    "old_room_lantern",
    "haunted_haveli_exterior",
    "misty_village_road",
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
    "behind_hero_lurking",
    "peeking_from_door_or_window",
    "slow_gliding_closer",
    "sudden_flicker_manifest",
    "speaking_ominously",
]

ALLOWED_SHOT_PLANS = [
    "intro_cinematic_establish",
    "suspense_hero_search_cuts",
    "behind_hero_lurk_cuts",
    "dialogue_two_person_cuts",
    "ghost_reveal_cross_cuts",
    "climax_intense_faceoff",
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

    chosen_editing = EDITING_STYLES[3] if script.get("is_true_story") else EDITING_STYLES[ep_num % 3]

    scene_digest = []
    for sc in script["scenes"]:
        sample_lines = " | ".join(d["text"][:80] for d in sc["dialogues"][:2])
        scene_digest.append(
            {
                "scene_id": sc["scene_id"],
                "act": sc.get("act", 1),
                "scene_title": sc.get("scene_title", ""),
                "location_detail": sc.get("location_detail", ""),
                "ghost_present": sc.get("ghost_present", False),
                "hero_aware_of_ghost": sc.get("hero_aware_of_ghost", False),
                "ghost_visibility": sc.get("ghost_visibility", "none"),
                "emotion_intensity": sc.get("emotion_intensity", 5),
                "dialogue_preview": sample_lines,
            }
        )

    prompt = f"""
Tum ek Master Horror Film Director aur Cinematographer ho.
Har scene ke liye dynamic CAMERA CUTS, CRISP GRANNY-STYLE LIGHTING, aur LOGICAL GHOST POSITIONING plan karo.

EPISODE INFO:
- TITLE: {script['title_hindi']}
- TRUE STORY: {script.get('is_true_story', False)}
- LOCATION: {script['setting_location']}
- HERO DNA: {json.dumps(script['hero_dna'], ensure_ascii=False)}
- GHOST DNA (100% LOCKED): {json.dumps(script['ghost_dna'], ensure_ascii=False)}

AVAILABLE CODES:
- ANIMATION STYLES: {list(ANIMATION_STYLES.keys())}
- LIGHTING CODES: {json.dumps({k: v['name'] for k, v in LIGHTING_CODES.items()})}
- CAMERA CODES: {json.dumps(CAMERA_CODES)}
- ALLOWED ENVIRONMENTS: {ALLOWED_ENVIRONMENTS}
- ALLOWED HERO ACTIONS: {ALLOWED_HERO_ACTIONS}
- ALLOWED GHOST ACTIONS: {ALLOWED_GHOST_ACTIONS}
- ALLOWED SHOT PLANS: {ALLOWED_SHOT_PLANS}
- ALLOWED SFX: {ALLOWED_SFX}

STRICT CINEMA LOGIC RULES:
1. NO STUPID GHOST PLACEMENT: Agar `hero_aware_of_ghost` FALSE hai (hero abhi dhoondh raha hai ya anjaan hai), toh `shot_plan` sirf `suspense_hero_search_cuts` ya `behind_hero_lurk_cuts` rakho aur `ghost_action` sirf `hidden`, `behind_hero_lurking`, ya `peeking_from_door_or_window` rakho — kabhi bhi hero ke saamne mat khada karo!
2. FACE-TO-FACE ONLY WHEN SEEN: Sirf jab `hero_aware_of_ghost` TRUE ho, tab `ghost_reveal_cross_cuts` ya `climax_intense_faceoff` use karo taaki camera Hero ke dare chehre aur Bhoot ke beech cut kare!
3. GRANNY-GAME CLEAR LIGHTING: Har scene mein lighting fresh aur clear rakho (andhera itna na ho ki ghar ya chehra dhundhla/kala dikhe).
4. CONSTANT SUBTLE HORROR SUSPENSE BGM: Har scene mein suspenseful horror BGM mood chuno (halka-halka darawna music jo kabhi boring na lage).
5. Scene 1 ke liye `shot_plan: "intro_cinematic_establish"` rakho.

ALL SCENES:
{json.dumps(scene_digest, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "master_config": {{
    "TITLE": "{script['title_hindi']}",
    "LENGTH": "{max(12, int(round(script.get('estimated_minutes', 15))))} min+",
    "ANIMATION_STYLE": "ANIM-01 | ANIM-02 | ANIM-03 | ANIM-04",
    "PRIMARY_LIGHTING": "LIGHT-01..05",
    "SCARE_STYLE": "SCARE-01 | SCARE-02 | SCARE-03",
    "SAFETY": "SAFE-ON",
    "CAPTIONS": "OFF"
  }},
  "visual_dna_lock": {{
    "hero": {{
      "gender": "male | female",
      "skin_hex": "#d9a37c",
      "hair_hex": "#181a24",
      "shirt_hex": "#3d5e73",
      "scarf_or_jacket_hex": "#7a463b",
      "pants_hex": "#28303d",
      "prop_type": "lantern | flashlight",
      "prop_glow_hex": "#ffd06b"
    }},
    "ghost": {{
      "silhouette_type": "tall_saree_woman | hunched_shadow_spirit | floating_mist_figure | hollow_eyed_watcher",
      "garment_hex": "#dce6f0",
      "aura_hex": "#8fd4f0",
      "eye_glow_hex": "#f0fcff",
      "hair_style": "long_flowing | wispy_smoke | hooded_cloak"
    }}
  }},
  "scene_directions": [
    {{
      "scene_id": 1,
      "environment": "one of ALLOWED_ENVIRONMENTS",
      "lighting_code": "LIGHT-01..05",
      "camera_code": "CAM-01..08",
      "shot_plan": "one of ALLOWED_SHOT_PLANS",
      "hero_action": "one of ALLOWED_HERO_ACTIONS",
      "ghost_action": "one of ALLOWED_GHOST_ACTIONS",
      "hero_aware_of_ghost": false,
      "weather_fx": "mist | light_dust | heavy_rain | drizzle_lightning",
      "lantern_flicker": 0.28,
      "min_brightness_boost": 1.12,
      "bgm_mood": "eerie_musicbox | tense_strings | deep_silence_build | chase_pulse | tragic_haunting | climax_dread",
      "bgm_volume_db": -14,
      "sfx_cues": ["wind_howl", "clock_ticking"],
      "scare_peak_at_percent": 0.0
    }}
  ]
}}
"""

    print("[02_QuantumDirector] Planning logical multi-angle camera cuts, Granny-clear lighting & Ghost DNA...")
    plan = None
    last_err = None
    for attempt in range(3):
        try:
            raw = call_gemini(
                prompt=prompt,
                system_instruction="You are a master horror film director. Output strictly valid JSON covering ALL scenes.",
                expect_json=True,
                temperature=0.52,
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
                "skin_hex": "#d9a37c",
                "hair_hex": "#181a24",
                "shirt_hex": "#3d5e73",
                "scarf_or_jacket_hex": "#7a463b",
                "pants_hex": "#28303d",
                "prop_type": "lantern",
                "prop_glow_hex": "#ffd06b",
            },
            "ghost": {
                "silhouette_type": "tall_saree_woman",
                "garment_hex": "#dce6f0",
                "aura_hex": "#8fd4f0",
                "eye_glow_hex": "#f0fcff",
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
        light = d.get("lighting_code") if d.get("lighting_code") in LIGHTING_CODES else mc.get("PRIMARY_LIGHTING", "LIGHT-03")
        if light not in LIGHTING_CODES:
            light = "LIGHT-03"
        cam = d.get("camera_code") if d.get("camera_code") in CAMERA_CODES else f"CAM-0{((sid - 1) % 7) + 1}"
        h_act = d.get("hero_action") if d.get("hero_action") in ALLOWED_HERO_ACTIONS else "walking_cautiously"
        g_act = d.get("ghost_action") if d.get("ghost_action") in ALLOWED_GHOST_ACTIONS else "hidden"

        # ENFORCE SPATIAL LOGIC: If hero hasn't seen ghost yet, NEVER put ghost face-to-face!
        aware = bool(sc.get("hero_aware_of_ghost", d.get("hero_aware_of_ghost", False)))
        ghost_present = bool(sc.get("ghost_present", False)) or (g_act != "hidden")

        if sid == 1:
            shot_plan = "intro_cinematic_establish"
            g_act = "peeking_from_door_or_window" if ghost_present else "hidden"
            aware = False
        elif not ghost_present:
            g_act = "hidden"
            shot_plan = d.get("shot_plan") if d.get("shot_plan") in ("suspense_hero_search_cuts", "dialogue_two_person_cuts") else "suspense_hero_search_cuts"
        elif not aware:
            # Hero is unaware -> Ghost MUST lurk behind back or peek through distant door/window!
            if g_act in ("sudden_flicker_manifest", "speaking_ominously", "slow_gliding_closer"):
                g_act = "behind_hero_lurking"
            shot_plan = "behind_hero_lurk_cuts"
        else:
            # Hero actively sees/confronts ghost -> dramatic cross-cut between Hero face & Ghost!
            if g_act in ("hidden", "behind_hero_lurking"):
                g_act = "speaking_ominously"
            shot_plan = d.get("shot_plan") if d.get("shot_plan") in ("ghost_reveal_cross_cuts", "climax_intense_faceoff") else "ghost_reveal_cross_cuts"

        sfx_list = [s for s in d.get("sfx_cues", ["wind_howl"]) if s in ALLOWED_SFX] or ["wind_howl"]

        normalized_dirs.append(
            {
                "scene_id": sid,
                "environment": env,
                "lighting_code": light,
                "camera_code": cam,
                "shot_plan": shot_plan,
                "hero_aware_of_ghost": aware,
                "hero_action": h_act,
                "ghost_action": g_act,
                "weather_fx": d.get("weather_fx", "light_dust"),
                "lantern_flicker": float(d.get("lantern_flicker", 0.28)),
                "min_brightness_boost": max(1.06, min(1.22, float(d.get("min_brightness_boost", 1.12)))),
                "bgm_mood": d.get("bgm_mood", "eerie_musicbox"),
                "bgm_volume_db": float(d.get("bgm_volume_db", -14)),
                "sfx_cues": sfx_list,
                "scare_peak_at_percent": float(d.get("scare_peak_at_percent", 0.0)),
            }
        )

    plan["scene_directions"] = normalized_dirs

    out_path = WORK_DIR / "02_direction_plan.json"
    out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[02_QuantumDirector] V2 Cinema Direction Locked -> Style={mc['ANIMATION_STYLE']}, "
        f"Edit={chosen_editing['code']}, Scenes={len(normalized_dirs)}"
    )
    return plan


if __name__ == "__main__":
    create_quantum_direction_plan()
