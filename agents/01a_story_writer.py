import json
import random
import time
from agents.config import (
    WORK_DIR,
    AUDIO_DIR,
    SCENES_DIR,
    load_story_memory,
    call_gemini,
    parse_json_safely,
)

# 8 completely different Indian horror sub-genres (auto-rotates so NO two videos ever repeat)
STORY_ARCHETYPES = [
    {
        "id": "ARCH_BHOOT_BANGLA",
        "name": "Gaon / Shehar ka Purana Bhoot Bangla",
        "vibe": "Isolated old mansion or ancestral bungalow with a dark buried past and terrifying chase.",
        "starter_beats": ["village_road_night", "bangla_exterior_night", "old_hall_interior"],
    },
    {
        "id": "ARCH_HIGHWAY_NIGHT",
        "name": "Sunsaan Highway aur Raat ka Safar",
        "vibe": "Late-night drive, lonely dhaba or shortcut road, sinister passenger and midnight pursuit.",
        "starter_beats": ["highway_night_road", "car_interior_night", "dhaba_or_busstop_night"],
    },
    {
        "id": "ARCH_RAILWAY_JOURNEY",
        "name": "Aakhiri Train aur Sunsaan Station",
        "vibe": "Midnight train compartment, unscheduled halt at an eerie station, impossible co-passenger.",
        "starter_beats": ["railway_station_night", "train_compartment_night", "foggy_tracks_night"],
    },
    {
        "id": "ARCH_HOSTEL_PG",
        "name": "Hostel / Kiraye ka Kamra Mystery",
        "vibe": "Student hostel or rented flat, locked adjacent room, sudden midnight knocks and corridor chase.",
        "starter_beats": ["hostel_corridor_night", "bedroom_interior_night", "terrace_night"],
    },
    {
        "id": "ARCH_FOREST_VILLAGE",
        "name": "Jungle ka Rasta aur Gaon ka Shraap",
        "vibe": "Remote village near dense forest, forbidden path after sunset, relentless pursuit through trees.",
        "starter_beats": ["village_day_street", "forest_path_night", "old_temple_or_ghat"],
    },
    {
        "id": "ARCH_CURSED_OBJECT",
        "name": "Purani Shraapit Cheez / Antique",
        "vibe": "An old mirror, radio, trunk, or painting brought home that unleashes escalating mind games.",
        "starter_beats": ["market_or_street_day", "living_room_night", "clue_object_closeup"],
    },
    {
        "id": "ARCH_NIGHT_SHIFT",
        "name": "Raat ki Duty (Hospital / Security / Office)",
        "vibe": "Alone on night shift in an old hospital wing or dak-bungalow with eerie corridor encounters.",
        "starter_beats": ["hospital_or_office_corridor", "old_hall_interior", "dark_stairs_search"],
    },
    {
        "id": "ARCH_FAMILY_SECRET",
        "name": "Purane Ghar ka Daba Hua Raaz",
        "vibe": "Returning to an ancestral home where elders hide a chilling decades-old secret.",
        "starter_beats": ["courtyard_day", "courtyard_night", "storeroom_dark"],
    },
]

HOOK_STYLES = [
    "IN_MEDIA_RES_CHASE: Start straight in the middle of a breathless 10-second escape/danger moment, then cut back to explain how this nightmare began.",
    "STRANGE_LOCAL_WARNING: Open with a chilling warning from a local/elder that the hero laughed off—until midnight.",
    "IMPOSSIBLE_CLUE: Open with a shocking physical clue found in daylight that makes zero logical sense.",
    "MIDNIGHT_CALL_OR_KNOCK: Open with a terrifying midnight knock or phone call from someone who shouldn't be there.",
    "FORBIDDEN_PLACE_FACT: Open with an eerie local mystery about a real-feeling Indian place and drop straight into the hero's arrival.",
    "PSYCHOLOGICAL_TRAP: Open with a sharp relatable question that instantly triggers curiosity and dives into the incident.",
]

TWIST_STYLES = [
    "THE_HELPER_WAS_THE_SPIRIT: The person guiding or comforting the hero all night had actually died years ago.",
    "HIDDEN_GUILT_CONFESSION: Someone the hero completely trusted caused the tragedy years back.",
    "WRONG_PLACE_OR_TIME: The house, dhaba, or train coach the hero entered had been shut down decades ago.",
    "MIMIC_VOICE_TRAP: The familiar voice calling the hero was the entity mimicking a loved one.",
    "WARNING_NOT_ATTACK: The spirit wasn't trying to kill the hero—it was trying to stop a real hidden betrayal.",
    "DAYLIGHT_CHILL_CLIFFHANGER: Everything seems over in morning sunlight, until one final undeniable sign proves it came home with them.",
]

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
    "light_flicker_room",
    "hero_shock_closeup",
    "hero_running_panting",
    "hero_running_lookback",
    "ghost_chasing_pursuit",
    "ghost_flash_01s",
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
    "running_panting_chase",
    "sudden_riser_hit",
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

ALLOWED_EMOTIONS = [
    "calm_mystery",
    "hushed_dread",
    "chilling_suspense",
    "sudden_jolt",
    "nervous",
    "trembling_fear",
    "panting_panic",
    "shocked_shout",
    "whisper",
    "eerie_ghost",
]

# 8 tight, twist-packed chapters (only 2-3 scenes per call = rich 13-15 min story with ZERO padding!)
CHAPTERS_BLUEPRINT = [
    {
        "chapter": 1,
        "act_number": 1,
        "name": "EXPLOSIVE_HOOK_AND_ARRIVAL",
        "scene_range": (1, 2),
        "target_words": 280,
        "goal": (
            "Scene 1: Hit the assigned HOOK STYLE in the very first 5 seconds—instant curiosity, zero boring warmup! "
            "Scene 2: Show the hero arriving at the exact Indian location step-by-step (e.g., road -> exterior -> entering) "
            "and noticing the very first unsettling detail."
        ),
    },
    {
        "chapter": 2,
        "act_number": 1,
        "name": "STRANGE_RULES_AND_ELDER_WARNING",
        "scene_range": (3, 5),
        "target_words": 380,
        "goal": (
            "Introduce 1-2 realistic local/family characters with natural spoken dialogues. "
            "An elder or local gives an eerie warning or strict nighttime rule that the hero doesn't fully take seriously. "
            "Night settles in; strange footsteps, temperature drop, or a bizarre clue raises real tension."
        ),
    },
    {
        "chapter": 3,
        "act_number": 2,
        "name": "FIRST_SUPERNATURAL_JOLT",
        "scene_range": (6, 7),
        "target_words": 280,
        "goal": (
            "First undeniable midnight horror event! Build dead-quiet tension (`hushed_dread`), then strike suddenly "
            "(`sudden_jolt`) with a 0.15s flash (`ghost_flash_01s`) -> `hero_shock_closeup` and physical evidence left behind."
        ),
    },
    {
        "chapter": 4,
        "act_number": 2,
        "name": "DAYTIME_INQUIRY_AND_TWIST_ONE",
        "scene_range": (8, 10),
        "target_words": 380,
        "goal": (
            "Morning confrontation: someone close gives a shaky excuse or half-truth to hide the incident. "
            "Then in daylight (street/market/temple/ghat), an outsider or old witness drops TWIST #1—a shocking fact "
            "that completely exposes the lie and flips the entire mystery upside down!"
        ),
    },
    {
        "chapter": 5,
        "act_number": 3,
        "name": "FORBIDDEN_CLUE_AND_DARK_HISTORY",
        "scene_range": (11, 12),
        "target_words": 290,
        "goal": (
            "Driven by Twist #1, the hero secretly enters a locked/forbidden area (storeroom, old wing, trunk, or dark corridor) "
            "and discovers a chilling clue (`clue_object_closeup`) revealing exact dates, names, and a buried tragedy."
        ),
    },
    {
        "chapter": 6,
        "act_number": 3,
        "name": "TWIST_TWO_AND_THE_TRAP_CLOSES",
        "scene_range": (13, 15),
        "target_words": 390,
        "goal": (
            "Drop TWIST #2 (a trusted person's hidden involvement, mimic voice trap, or the escape route mysteriously sealed)! "
            "Storm/flickering lights strike, tension hits boiling point, and the entity finally confronts the hero face-to-face."
        ),
    },
    {
        "chapter": 7,
        "act_number": 4,
        "name": "HEART_POUNDING_CHASE_AND_CONFRONTATION",
        "scene_range": (16, 18),
        "target_words": 390,
        "goal": (
            "FULL HIGH-ADRENALINE CHASE & CLIMAX FACE-OFF! Use rapid 0.15s–1.1s action cuts inside `shots`: "
            "`hero_running_panting` (hero sprinting & breathing hard, face visible) -> `ghost_chasing_pursuit` (ghost actively chasing) "
            "-> `hero_running_lookback` -> `ghost_flash_01s`, paired with `panting_panic` emotion and `running_panting_chase` SFX! "
            "Cornered at the climax, the horrifying truth comes crashing out."
        ),
    },
    {
        "chapter": 8,
        "act_number": 4,
        "name": "TWIST_THREE_AND_FINAL_PART2_CLIFFHANGER",
        "scene_range": (19, 20),
        "target_words": 290,
        "goal": (
            "Execute the assigned TWIST STYLE (TWIST #3) with maximum emotional shock. "
            "Then give 10 seconds of false morning relief (`daylight_twist_ending`)... before dropping ONE FINAL GOOSEBUMPS TWIST #4 "
            "proving the nightmare isn't over, followed by a crisp 1-line channel outro."
        ),
    },
]


def _pick_fresh_creative_combo(brief: dict, memory: dict) -> tuple[dict, str, str]:
    used_archs = memory.get("used_archetypes", [])[-4:]
    used_hooks = memory.get("used_hooks", [])[-3:]
    used_twists = memory.get("used_twists_styles", [])[-3:]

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
    elif any(k in loc_text for k in ("forest", "jungle", "जंगल", "मंदिर", "घाट")):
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
        '- "NARRATOR_MAIN" : Main Expressive Storyteller (~65% of lines — shifts tone dynamically from hushed_dread to sudden_jolt!)',
        f'- "{hero_voice}" : {hero_name} (Main Hero — speaks live dialogues, reacts in real panic/panting during chases!)',
    ]
    for sc in supports:
        vp = sc.get("voice_profile", "SIDE_MALE")
        if vp not in ALLOWED_VOICE_PROFILES or vp == "NARRATOR_MAIN":
            vp = "SIDE_MALE"
        lines.append(f'- "{vp}" : {sc.get("name", "Suresh")} ({sc.get("role", "Supporting character")})')

    ghost_voice = ghost.get("gender_voice", "GHOST_FEMALE")
    if ghost_voice not in ("GHOST_FEMALE", "GHOST_MALE"):
        ghost_voice = "GHOST_FEMALE"
    lines.append(f'- "{ghost_voice}" : {ghost.get("entity_name", "Unknown Entity")} (Supernatural entity)')
    return "\n".join(lines)


def _normalize_shots(dlg: dict, fallback_beat: str) -> list[dict]:
    raw_shots = dlg.get("shots")
    clean = []
    if isinstance(raw_shots, list):
        for sh in raw_shots:
            if not isinstance(sh, dict):
                continue
            b = sh.get("beat", fallback_beat)
            if b not in ALLOWED_VISUAL_BEATS:
                b = fallback_beat
            item = {"beat": b}
            if "sec" in sh and sh["sec"] is not None:
                try:
                    item["sec"] = max(0.1, min(12.0, float(sh["sec"])))
                except Exception:
                    item["share"] = 1.0
            else:
                try:
                    item["share"] = max(0.04, min(1.0, float(sh.get("share", 0.5))))
                except Exception:
                    item["share"] = 0.5
            clean.append(item)
    if not clean:
        vb = dlg.get("visual_beat", fallback_beat)
        if vb not in ALLOWED_VISUAL_BEATS:
            vb = fallback_beat
        clean = [{"beat": vb, "share": 1.0}]
    return clean[:5]


def _count_scenes_words(scenes: list) -> int:
    total = 0
    for sc in scenes:
        for d in sc.get("dialogues", []):
            total += len(str(d.get("text", "")).split())
    return total


def _clear_old_episode_cache() -> None:
    """Removes stale files from any previous episode so the new 13-15 min story renders cleanly."""
    for fname in ("01b_final_script.json", "02_direction_plan.json", "03_audio_timeline.json"):
        (WORK_DIR / fname).unlink(missing_ok=True)
    for wav in AUDIO_DIR.glob("scene_*_voice.wav"):
        wav.unlink(missing_ok=True)
    for wav in AUDIO_DIR.glob("scene_*_mix.wav"):
        wav.unlink(missing_ok=True)
    for mp4 in SCENES_DIR.glob("scene_*.mp4"):
        mp4.unlink(missing_ok=True)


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
        f"[01a_Writer] Writing Full-Length 8-Chapter Twist Horror Script (13-15 min native) -> "
        f"Title: {brief['title_hindi']} | Genre: {archetype['id']}"
    )

    for ch in CHAPTERS_BLUEPRINT:
        s_start, s_end = ch["scene_range"]
        n_scenes = s_end - s_start + 1
        min_ch_words = int(ch["target_words"] * 0.72)

        print(
            f"[01a_Writer] Writing Chapter {ch['chapter']}/8 ({ch['name']}, "
            f"Scenes {s_start}-{s_end}, Target: {ch['target_words']} words)..."
        )

        best_data = None
        best_words = 0

        for attempt in range(3):
            length_reminder = (
                f"\nIMPORTANT: Previous attempt only wrote {best_words} words! "
                f"Write FULL rich plot beats with 8-10 dialogues PER SCENE so these {n_scenes} scenes reach at least {ch['target_words']} Hindi words (NO filler, pure suspense & twists!)."
                if attempt > 0
                else ""
            )

            prompt = f"""
You are an Original Indian Cinematic Horror Screenwriter & Film Editor.
Write CHAPTER {ch['chapter']} of 8 ({ch['name']}) for a gripping 13–15 minute long-form Hindi horror film.
This must feel like a full cinema thriller packed with REAL plot progression, sharp clues, and twist after twist — NEVER rushed, NEVER padded!

EPISODE IDENTITY:
- Title: {brief['title_hindi']}
- True Story Mode?: {brief.get('is_true_story', False)}
- Real Facts: {brief.get('real_facts_summary', [])}
- Genre Archetype: {archetype['name']} ({archetype['vibe']})
- Opening Hook Style (Chapter 1): {hook_style}
- Final Twist Style (Chapter 8): {twist_style}
- Setting: {brief['setting_location']}
- Hero DNA: {json.dumps(brief['hero_dna'], ensure_ascii=False)}
- Entity DNA: {json.dumps(brief['ghost_dna'], ensure_ascii=False)}
- Recent Titles to NEVER repeat: {json.dumps(memory.get('used_titles', [])[-8:], ensure_ascii=False)}

MULTI-VOICE CAST:
{cast_guide}

STORY SO FAR:
{story_so_far_summary}

CHAPTER {ch['chapter']} MISSION (SCENES {s_start} TO {s_end}):
{ch['goal']}
{length_reminder}

STRICT WRITING & CUTTING RULES:
1. FULL SCENE DEPTH (NO 2-LINE SUMMARIES!): Generate EXACTLY {n_scenes} scene(s) (`scene_id` {s_start} to {s_end}). EVERY SINGLE SCENE must have **8 to 10 gripping dialogues** (~120–145 Devanagari Hindi words per scene, totaling ~{ch['target_words']}+ words for this chapter).
2. MULTI-VOICE ENGAGEMENT: Mix ~65% expressive `"NARRATOR_MAIN"` + ~35% live spoken character dialogues (`HERO_*`, `SIDE_*`, `ELDER_*`, `GHOST_*`) so it's alive and never monotone!
3. STORY-DRIVEN `shots` TIMING (0.15s to 4s): Every dialogue has a `"shots"` array matching the action!
   - During chases/shocks, cut fast: `[{{"beat": "hero_running_panting", "sec": 1.0}}, {{"beat": "ghost_chasing_pursuit", "sec": 0.9}}, {{"beat": "hero_running_lookback", "sec": 0.9}}]` or `[{{"beat": "old_hall_interior", "sec": 0.8}}, {{"beat": "ghost_flash_01s", "sec": 0.15}}, {{"beat": "hero_shock_closeup", "share": 1.0}}]`.
   - During calm dialogue, 1–2 shots is fine.
4. REAL EMOTIONAL SHIFTS: Use `hushed_dread` before a scare, then immediately hit `sudden_jolt`, `panting_panic`, or `shocked_shout`!
5. TORCH RULE (`hold_torch`): Default `false`! Set `true` ONLY during actual darkness/power-cut search.
6. NATURAL ADDICTIVE HINDI: Everyday bolchaal Devanagari Hindi (11–20 words per dialogue). Zero boring textbook prose.
7. SAFE-ON: Original story, zero graphic gore, zero self-harm.

ALLOWED_VISUAL_BEATS: {ALLOWED_VISUAL_BEATS}
ALLOWED_BEAT_SFX: {ALLOWED_BEAT_SFX}
ALLOWED_EMOTIONS: {ALLOWED_EMOTIONS}

Return ONLY valid JSON:
{{
  "chapter": {ch['chapter']},
  "chapter_summary_for_next": "2-3 sentence summary of clues, character names & twists introduced here",
  "scenes": [
    {{
      "scene_id": {s_start},
      "act": {ch['act_number']},
      "scene_title": "Short title",
      "location_detail": "Exact Indian place",
      "visual_action_summary": "Action happening here",
      "time_of_day": "night | day | evening | storm_night",
      "ghost_present": false,
      "hero_aware_of_ghost": false,
      "emotion_intensity": 6,
      "dialogues": [
        {{
          "speaker_name": "Narrator",
          "voice_profile": "NARRATOR_MAIN",
          "emotion": "hushed_dread",
          "shots": [
            {{"beat": "bangla_exterior_night", "sec": 1.4}},
            {{"beat": "old_hall_interior", "share": 1.0}}
          ],
          "hold_torch": false,
          "sfx_sound": "",
          "sfx_pop_word": "",
          "pause_after_ms": 220,
          "text": "Natural gripping Devanagari Hindi line..."
        }}
      ]
    }}
  ]
}}
"""
            try:
                raw = call_gemini(
                    prompt=prompt,
                    system_instruction="You are an original Indian horror screenwriter. Write full, rich scenes (8-10 dialogues per scene) in valid JSON without unescaped quotes.",
                    expect_json=True,
                    temperature=0.88,
                    max_output_tokens=24576,
                )
                parsed = parse_json_safely(raw)
                cand_scenes = parsed.get("scenes", [])
                if cand_scenes and len(cand_scenes) >= n_scenes:
                    w_cnt = _count_scenes_words(cand_scenes)
                    avg_lines = sum(len(s.get("dialogues", [])) for s in cand_scenes) / max(1, len(cand_scenes))
                    print(
                        f"    -> Chapter {ch['chapter']} attempt {attempt+1}: "
                        f"{len(cand_scenes)} scenes, {w_cnt} words (avg {avg_lines:.1f} lines/scene)"
                    )
                    if w_cnt > best_words:
                        best_data = parsed
                        best_words = w_cnt
                    if w_cnt >= min_ch_words and avg_lines >= 6.0:
                        break
            except Exception as e:
                print(f"[01a_Writer] Chapter {ch['chapter']} attempt {attempt+1} retry: {e}")
                time.sleep(5)

        if not best_data:
            raise RuntimeError(f"Failed to generate Chapter {ch['chapter']} after 3 retries.")

        all_scenes.extend(best_data["scenes"][:n_scenes])
        story_so_far_summary += f"\nChapter {ch['chapter']}: {best_data.get('chapter_summary_for_next', '')}"
        time.sleep(1.5)

    total_words = 0
    for idx, scene in enumerate(all_scenes, start=1):
        scene["scene_id"] = idx
        scene["hero_aware_of_ghost"] = bool(scene.get("hero_aware_of_ghost", False))
        scene["time_of_day"] = scene.get("time_of_day", "night")
        for d in scene.get("dialogues", []):
            total_words += len(str(d.get("text", "")).split())
            vp = d.get("voice_profile", "NARRATOR_MAIN")
            d["voice_profile"] = vp if vp in ALLOWED_VOICE_PROFILES else "NARRATOR_MAIN"
            em = d.get("emotion", "chilling_suspense")
            d["emotion"] = em if em in ALLOWED_EMOTIONS else "chilling_suspense"
            d["shots"] = _normalize_shots(d, archetype["starter_beats"][0])
            d["visual_beat"] = d["shots"][0]["beat"]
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
        "estimated_minutes": round(total_words / 146.0, 1),
        "scenes": all_scenes,
    }

    _clear_old_episode_cache()
    out_path = WORK_DIR / "01a_draft_script.json"
    out_path.write_text(json.dumps(draft_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01a_Writer] NATIVE LONG-FORM SCRIPT COMPLETE -> {len(all_scenes)} scenes, {total_words} words "
        f"(~{draft_script['estimated_minutes']} min) | Genre: {archetype['id']}"
    )
    return draft_script


if __name__ == "__main__":
    write_master_script()
