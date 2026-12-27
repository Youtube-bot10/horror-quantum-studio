import json
import random
import time
from agents.config import (
    WORK_DIR,
    load_story_memory,
    call_gemini,
    parse_json_safely,
)

# 8 completely different Indian horror sub-genres (rotates automatically so NO two videos repeat!)
STORY_ARCHETYPES = [
    {
        "id": "ARCH_BHOOT_BANGLA",
        "name": "Gaon / Shehar ka Purana Bhoot Bangla",
        "vibe": "Isolated old mansion or ancestral bungalow in a village/small town with a dark past.",
        "starter_beats": ["village_road_night", "bangla_exterior_night", "old_hall_interior"],
    },
    {
        "id": "ARCH_HIGHWAY_NIGHT",
        "name": "Sunsaan Highway aur Raat ka Safar",
        "vibe": "Late-night drive, lonely petrol pump or highway dhaba, strange hitchhiker or shortcut road.",
        "starter_beats": ["highway_night_road", "car_interior_night", "dhaba_or_busstop_night"],
    },
    {
        "id": "ARCH_RAILWAY_JOURNEY",
        "name": "Aakhiri Train aur Sunsaan Station",
        "vibe": "Midnight train compartment, unscheduled halt at an abandoned station, strange co-passenger.",
        "starter_beats": ["railway_station_night", "train_compartment_night", "foggy_tracks_night"],
    },
    {
        "id": "ARCH_HOSTEL_PG",
        "name": "Hostel / Kiraye ka Kamra Mystery",
        "vibe": "Student hostel, rented flat, locked adjacent room, strange roommate or night guard warning.",
        "starter_beats": ["hostel_corridor_night", "bedroom_interior_night", "terrace_night"],
    },
    {
        "id": "ARCH_FOREST_VILLAGE",
        "name": "Jungle ka Rasta aur Gaon ka Shraap",
        "vibe": "Remote Indian village near dense woods, forbidden banyan/temple path after sunset.",
        "starter_beats": ["village_day_street", "forest_path_night", "old_temple_or_ghat"],
    },
    {
        "id": "ARCH_CURSED_OBJECT",
        "name": "Purani Shraapit Cheez / Antique",
        "vibe": "An old mirror, radio, trunk, painting, or phone brought home that triggers escalating terror.",
        "starter_beats": ["market_or_street_day", "living_room_night", "clue_object_closeup"],
    },
    {
        "id": "ARCH_NIGHT_SHIFT",
        "name": "Raat ki Duty (Hospital / Security / Office)",
        "vibe": "Alone on night shift in an old hospital wing, warehouse, or dak-bungalow with eerie CCTV/calls.",
        "starter_beats": ["hospital_or_office_corridor", "old_hall_interior", "dark_stairs_search"],
    },
    {
        "id": "ARCH_FAMILY_SECRET",
        "name": "Purane Ghar ka Daba Hua Raaz",
        "vibe": "Returning to an ancestral home where family elders hide a decades-old guilt and eerie rule.",
        "starter_beats": ["courtyard_day", "courtyard_night", "storeroom_dark"],
    },
]

# 6 completely different high-retention opening hooks (ZERO repetitive openings!)
HOOK_STYLES = [
    "IN_MEDIA_RES_DANGER: Start right in the middle of a terrifying moment (e.g. a phone call, knock, or strange voice at 2 AM), then rewind 24 hours to explain how it began.",
    "STRANGE_LOCAL_WARNING: Open with a chilling 2-sentence warning given by a local/elder that the protagonist laughed off—until that very night.",
    "EVIDENCE_FIRST: Open with a bizarre physical clue found in the morning that has no logical explanation, immediately pulling the viewer into the mystery.",
    "CONVERSATION_TRAP: Open with a short eerie 2-line exchange with someone who turns out to be impossible.",
    "UNUSUAL_INCIDENT_FACT: Open with an intriguing real-feeling Indian place/legend fact that smoothly introduces the protagonist's night there.",
    "DIRECT_QUESTION_MYSTERY: Open with a sharp relatable situation ('Kya aapne kabhi sunsaan sadak par...') that hooks curiosity in 5 seconds and dives straight into the story.",
]

# 6 distinct climax twist engines (so endings NEVER feel predictable!)
TWIST_STYLES = [
    "THE_HELPER_WAS_THE_SPIRIT: The person who guided or saved the hero all night had actually died years ago.",
    "HIDDEN_GUILT_CONFESSION: The haunting isn't random—someone the hero trusted caused the tragedy years back.",
    "TIME_LOOP_OR_WRONG_PLACE: The place/train/house the hero stayed in was abandoned or burnt down decades ago.",
    "MIMIC_VOICE_REVEAL: The voice calling the hero wasn't who they thought, exposing a chilling trap.",
    "UNFINISHED_PROMISE_TWIST: The spirit wasn't trying to harm the hero—it was warning them against a real hidden danger.",
    "CHILLING_OPEN_CLIFFHANGER: The nightmare seems over in bright daylight, until one final undeniable sign proves it followed them.",
]

# Universal dynamic Indian horror visual beats (matches ANY story setting!)
ALLOWED_VISUAL_BEATS = [
    "village_day_street",
    "village_road_night",
    "bangla_exterior_night",
    "old_hall_interior",
    "courtyard_day",
    "courtyard_night",
    "bedroom_interior_night",
    "living_room_night",
    "hostel_corridor_night",
    "hospital_or_office_corridor",
    "storeroom_dark",
    "dark_stairs_search",
    "terrace_night",
    "highway_night_road",
    "car_interior_night",
    "dhaba_or_busstop_night",
    "railway_station_night",
    "train_compartment_night",
    "foggy_tracks_night",
    "forest_path_night",
    "old_temple_or_ghat",
    "market_or_street_day",
    "rainy_storm_night",
    "hero_shock_closeup",
    "character_talk_closeup",
    "elder_warning_closeup",
    "clue_object_closeup",
    "door_or_window_scare",
    "ghost_behind_hero",
    "ghost_reveal_closeup",
    "daylight_twist_ending",
]

ALLOWED_BEAT_SFX = [
    "",
    "footsteps_slow",
    "door_knock",
    "door_creak",
    "window_tap",
    "object_drop",
    "thunder_boom",
    "rain_storm",
    "wind_howl",
    "train_or_horn_distant",
    "clock_tick",
    "heartbeat_fast",
    "whisper_eerie",
    "shock_sting",
    "anklets_or_bell",
]

ALLOWED_VOICE_PROFILES = [
    "NARRATOR_MAIN",
    "HERO_MALE",
    "HERO_FEMALE",
    "SIDE_MALE",
    "SIDE_FEMALE",
    "ELDER_MALE",
    "ELDER_FEMALE",
    "GHOST_FEMALE",
    "GHOST_MALE",
]

ACTS_BLUEPRINT = [
    {
        "act_number": 1,
        "act_name": "FRESH_HOOK_AND_WORLD_ENTRY",
        "scene_range": (1, 5),
        "target_words": 560,
        "goal": (
            "Scene 1 opens with the assigned HOOK STYLE in the first 8 seconds—zero boring filler! "
            "Establish the exact Indian setting visually step-by-step (e.g., if it's a village mansion, show the village first, then the mansion outside, then entering inside). "
            "Introduce the protagonist and 1-2 realistic characters with short, natural dialogues while the Main Narrator smoothly drives ~75% of the story. "
            "Plant 1-2 subtle eerie clues before the first scare."
        ),
    },
    {
        "act_number": 2,
        "act_name": "ESCALATION_AND_FIRST_TWIST",
        "scene_range": (6, 10),
        "target_words": 580,
        "goal": (
            "First undeniable supernatural event occurs! Build genuine suspense and emotional character reactions. "
            "Include a sharp TWIST #1 (e.g., a local/witness contradicts what the hero believed, or a strange clue proves something is terribly wrong). "
            "Keep scenes visually moving—mix locations, daytime inquiry/clues, and tense night moments."
        ),
    },
    {
        "act_number": 3,
        "act_name": "DEEP_MYSTERY_AND_TRAP",
        "scene_range": (11, 15),
        "target_words": 600,
        "goal": (
            "The escape gets cut off or the truth goes much deeper (TWIST #2). "
            "Characters speak with real fear and urgency—hero investigates the core mystery/clue and realizes the true danger. "
            "First chilling close encounter with the supernatural entity (smartly built up, never cheesy)."
        ),
    },
    {
        "act_number": 4,
        "act_name": "CLIMAX_REVEAL_AND_SIGNATURE_ENDING",
        "scene_range": (16, 20),
        "target_words": 620,
        "goal": (
            "Deliver the high-tension climax, execute the assigned TWIST STYLE with maximum goosebumps, and resolve the dark backstory. "
            "End with a crisp, memorable final twist beat and a natural 1-line channel outro inviting viewers to comment their thoughts & subscribe."
        ),
    },
]


def _pick_fresh_creative_combo(brief: dict, memory: dict) -> tuple[dict, str, str]:
    """Selects a fresh Archetype, Hook, and Twist that wasn't used in recent episodes."""
    used_archs = memory.get("used_archetypes", [])[-4:]
    used_hooks = memory.get("used_hooks", [])[-3:]
    used_twists = memory.get("used_twists_styles", [])[-3:]

    # Match brief's location naturally if possible, otherwise rotate fresh
    loc_text = (brief.get("setting_location", "") + " " + brief.get("title_hindi", "")).lower()
    preferred = None
    if any(k in loc_text for k in ("train", "station", "railway", "रेल", "स्टेशन")):
        preferred = STORY_ARCHETYPES[2]
    elif any(k in loc_text for k in ("highway", "road", "dhaba", "car", "हाईवे", "सड़क")):
        preferred = STORY_ARCHETYPES[1]
    elif any(k in loc_text for k in ("hostel", "pg", "flat", "room", "हॉस्टल", "कमरा")):
        preferred = STORY_ARCHETYPES[3]
    elif any(k in loc_text for k in ("hospital", "office", "guard", "अस्पताल", "ड्यूटी")):
        preferred = STORY_ARCHETYPES[6]
    elif any(k in loc_text for k in ("forest", "jungle", "jung", "जंगल", "मंदिर", "घाट")):
        preferred = STORY_ARCHETYPES[4]

    if preferred and preferred["id"] not in used_archs:
        archetype = preferred
    else:
        avail_archs = [a for a in STORY_ARCHETYPES if a["id"] not in used_archs] or STORY_ARCHETYPES
        archetype = random.choice(avail_archs)

    avail_hooks = [h for h in HOOK_STYLES if h[:18] not in used_hooks] or HOOK_STYLES
    avail_twists = [t for t in TWIST_STYLES if t[:18] not in used_twists] or TWIST_STYLES

    return archetype, random.choice(avail_hooks), random.choice(avail_twists)


def _build_cast_guide(brief: dict) -> str:
    hero = brief.get("hero_dna", {})
    ghost = brief.get("ghost_dna", {})
    supports = brief.get("supporting_characters", [])

    hero_name = hero.get("name", "Rohan")
    hero_voice = (
        "HERO_FEMALE"
        if hero_name.endswith(("a", "i", "ee", "ita", "ya"))
        and hero_name.lower() not in ("aditya", "shiva", "krishna", "surya", "arya")
        else "HERO_MALE"
    )

    lines = [
        '- "NARRATOR_MAIN" : Main Channel Storyteller (Handles ~75% of the script: smooth, gripping, emotional narration)',
        f'- "{hero_voice}" : {hero_name} (Main Protagonist — speaks live dialogues in tense/emotional moments)',
    ]
    for sc in supports:
        vp = sc.get("voice_profile", "SIDE_MALE")
        if vp not in ALLOWED_VOICE_PROFILES or vp == "NARRATOR_MAIN":
            vp = "SIDE_MALE"
        lines.append(f'- "{vp}" : {sc.get("name", "Suresh")} ({sc.get("role", "Supporting character")})')

    ghost_voice = ghost.get("gender_voice", "GHOST_FEMALE")
    if ghost_voice not in ("GHOST_FEMALE", "GHOST_MALE"):
        ghost_voice = "GHOST_FEMALE"
    lines.append(f'- "{ghost_voice}" : {ghost.get("entity_name", "Unknown Entity")} (Supernatural entity — speaks only in key chilling moments)')
    return "\n".join(lines)


def write_master_script() -> dict:
    brief_path = WORK_DIR / "00_episode_brief.json"
    if not brief_path.exists():
        raise FileNotFoundError("00_episode_brief.json missing! Run 00_true_story_researcher.py first.")

    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    memory = load_story_memory()
    archetype, hook_style, twist_style = _pick_fresh_creative_combo(brief, memory)
    cast_guide = _build_cast_guide(brief)

    all_scenes = []
    story_so_far_summary = "Kahani abhi shuru ho rahi hai."

    print(
        f"[01a_Writer] Writing 100% Original Horror Script -> "
        f"Title: {brief['title_hindi']} | Archetype: {archetype['id']}"
    )

    for act in ACTS_BLUEPRINT:
        s_start, s_end = act["scene_range"]
        print(f"[01a_Writer] Writing Act {act['act_number']}/4 ({act['act_name']}, Scenes {s_start}-{s_end})...")

        prompt = f"""
You are an Original Indian Cinematic Horror Screenwriter building a UNIQUE channel brand (NEVER copy any existing YouTube video or repeat old story templates!).

EPISODE CREATIVE IDENTITY (100% ORIGINAL FOR THIS EPISODE):
- Title: {brief['title_hindi']}
- True Story Mode?: {brief.get('is_true_story', False)}
- Real Facts (if any): {brief.get('real_facts_summary', [])}
- Assigned Story Archetype: {archetype['name']} ({archetype['vibe']})
- Assigned Opening Hook Style (for Act 1): {hook_style}
- Assigned Climax Twist Style (for Act 4): {twist_style}
- Setting Location: {brief['setting_location']}
- Hero DNA: {json.dumps(brief['hero_dna'], ensure_ascii=False)}
- Entity DNA: {json.dumps(brief['ghost_dna'], ensure_ascii=False)}
- Previous Titles/Locations to NEVER repeat: {json.dumps(memory.get('used_titles', [])[-8:], ensure_ascii=False)}

HYBRID VOICE CAST (75% NARRATOR + 25% LIVE CHARACTER DIALOGUES):
{cast_guide}

STORY SO FAR:
{story_so_far_summary}

ACT {act['act_number']} MISSION:
{act['goal']}

CRITICAL ORIGINALITY, EMOTION & VISUAL RULES:
1. HYBRID STORYTELLING (MOST IMPORTANT):
   - ~70-75% of lines MUST be spoken by `"NARRATOR_MAIN"` (smooth, gripping, suspenseful Hindi storytelling that keeps the listener hooked like an audiobook/cinema).
   - ~25-30% of lines MUST be actual live spoken dialogues by the characters (`HERO_MALE/FEMALE`, `SIDE_MALE/FEMALE`, `ELDER_MALE/FEMALE`, `GHOST_FEMALE/MALE`) at emotional, scary, warning, or dramatic moments—so the story feels alive and cinematic!
2. NATURAL, ADDICTIVE HINDI:
   - Write all spoken `text` in natural, everyday Devanagari Hindi (short punchy sentences of 10-22 words).
   - Zero boring slow descriptions, zero textbook words, zero flat reading—every scene must build real curiosity and dopamine!
3. STORY-MATCHED VISUAL PROGRESSION (`visual_beat`):
   - Every dialogue line MUST specify a `visual_beat` from ALLOWED_VISUAL_BEATS that matches what is literally happening in that line!
   - Example: If the narrator describes reaching a village then seeing an old bungalow then stepping inside, line 1 = `village_road_night`, line 2 = `bangla_exterior_night`, line 3 = `old_hall_interior`, line 4 (character warning) = `elder_warning_closeup`!
   - Change `visual_beat` frequently so the video feels dynamic and tailored strictly to THIS story.
4. LOGICAL TORCH RULE (`hold_torch`):
   - Keep `hold_torch: false` by default! Set `true` ONLY when the story explicitly mentions a power cut, dark basement/stairs, or holding a torch/lantern.
5. REALISTIC SFX (`sfx_sound` & `sfx_pop_word`):
   - Only on impactful moments (knock, thunder, creak, drop, gasp, ghost reveal), add a matching `sfx_sound` from ALLOWED_BEAT_SFX and short `sfx_pop_word` (optional, max 16 chars). Leave `""` on normal lines.
6. SAFE-ON MONETIZATION RULE: 100% original fiction/folklore, zero graphic gore, zero self-harm.
7. Generate exact {s_end - s_start + 1} scenes (scene_id {s_start} to {s_end}), 8-10 punchy lines per scene (~{act['target_words']} Hindi words).

ALLOWED_VISUAL_BEATS: {ALLOWED_VISUAL_BEATS}
ALLOWED_BEAT_SFX: {ALLOWED_BEAT_SFX}

Return ONLY valid JSON:
{{
  "act_number": {act['act_number']},
  "act_summary_for_next_act": "2-3 sentence summary of key plot events, character names & clues",
  "scenes": [
    {{
      "scene_id": {s_start},
      "act": {act['act_number']},
      "scene_title": "Short scene title",
      "location_detail": "Exact Indian place for this scene",
      "visual_action_summary": "What happens visually in this scene",
      "time_of_day": "night | day | evening | storm_night",
      "ghost_present": false,
      "hero_aware_of_ghost": false,
      "ghost_visibility": "none | behind_hero_back | distant_shadow | partial_peek | full_faceoff",
      "emotion_intensity": 6,
      "dialogues": [
        {{
          "speaker_name": "Narrator",
          "voice_profile": "NARRATOR_MAIN",
          "emotion": "chilling_suspense",
          "visual_beat": "bangla_exterior_night",
          "hold_torch": false,
          "sfx_sound": "",
          "sfx_pop_word": "",
          "pause_after_ms": 240,
          "text": "Natural gripping Devanagari Hindi line..."
        }}
      ]
    }}
  ]
}}
"""
        act_data = None
        for attempt in range(3):
            try:
                raw = call_gemini(
                    prompt=prompt,
                    system_instruction="You are an original Indian horror screenwriter. Return ONLY valid JSON without unescaped double quotes.",
                    expect_json=True,
                    temperature=0.90,
                    max_output_tokens=24576,
                )
                parsed = parse_json_safely(raw)
                if parsed.get("scenes") and len(parsed["scenes"]) >= 3:
                    act_data = parsed
                    break
            except Exception as e:
                print(f"[01a_Writer] Act {act['act_number']} attempt {attempt+1} retry: {e}")
                time.sleep(5)

        if not act_data:
            raise RuntimeError(f"Failed to generate Act {act['act_number']} after 3 retries.")

        all_scenes.extend(act_data["scenes"])
        story_so_far_summary += f"\nAct {act['act_number']}: {act_data.get('act_summary_for_next_act', '')}"
        time.sleep(2)

    total_words = 0
    for idx, scene in enumerate(all_scenes, start=1):
        scene["scene_id"] = idx
        scene["hero_aware_of_ghost"] = bool(scene.get("hero_aware_of_ghost", False))
        scene["time_of_day"] = scene.get("time_of_day", "night")
        for d in scene.get("dialogues", []):
            total_words += len(d.get("text", "").split())
            vp = d.get("voice_profile", "NARRATOR_MAIN")
            d["voice_profile"] = vp if vp in ALLOWED_VOICE_PROFILES else "NARRATOR_MAIN"
            vb = d.get("visual_beat", archetype["starter_beats"][0])
            d["visual_beat"] = vb if vb in ALLOWED_VISUAL_BEATS else "old_hall_interior"
            d["hold_torch"] = bool(d.get("hold_torch", False))
            sfx = d.get("sfx_sound", "")
            d["sfx_sound"] = sfx if sfx in ALLOWED_BEAT_SFX else ""
            d["sfx_pop_word"] = str(d.get("sfx_pop_word", "") or "")[:18]

    draft_script = {
        "title_hindi": brief["title_hindi"],
        "is_true_story": brief.get("is_true_story", False),
        "true_story_key": brief.get("true_story_key"),
        "story_archetype": archetype["id"],
        "hook_style": hook_style[:18],
        "twist_style": twist_style[:18],
        "hero_dna": brief["hero_dna"],
        "supporting_characters": brief.get("supporting_characters", []),
        "ghost_dna": brief["ghost_dna"],
        "setting_location": brief["setting_location"],
        "era_and_weather": brief["era_and_weather"],
        "plot_twists": brief["plot_twists"],
        "total_words": total_words,
        "estimated_minutes": round(total_words / 145.0, 1),
        "scenes": all_scenes,
    }

    out_path = WORK_DIR / "01a_draft_script.json"
    out_path.write_text(json.dumps(draft_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01a_Writer] Original Hybrid Script Complete -> {len(all_scenes)} scenes, {total_words} words "
        f"(~{draft_script['estimated_minutes']} min) | Genre: {archetype['id']}"
    )
    return draft_script


if __name__ == "__main__":
    write_master_script()
