\import importlib
import json
import time
from agents.config import (
    WORK_DIR,
    call_gemini,
    parse_json_safely,
)

_writer_mod = importlib.import_module("agents.01a_story_writer")
ALLOWED_VISUAL_BEATS = _writer_mod.ALLOWED_VISUAL_BEATS
ALLOWED_BEAT_SFX = _writer_mod.ALLOWED_BEAT_SFX
ALLOWED_VOICE_PROFILES = _writer_mod.ALLOWED_VOICE_PROFILES
ALLOWED_EMOTIONS = _writer_mod.ALLOWED_EMOTIONS
_normalize_shots = _writer_mod._normalize_shots


def polish_and_double_check_script() -> dict:
    draft_path = WORK_DIR / "01a_draft_script.json"
    if not draft_path.exists():
        raise FileNotFoundError("01a_draft_script.json missing! Run 01a_story_writer.py first.")

    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    scenes = draft.get("scenes", [])
    polished_scenes = []

    print(
        f"[01b_ScriptDoctor] V4 Dynamic-Cut, Emotion & Twist Audit for {len(scenes)} scenes "
        f"(Words: {draft.get('total_words', 0)})..."
    )

    chunk_size = 5
    total_blocks = (len(scenes) + chunk_size - 1) // chunk_size

    for i in range(0, len(scenes), chunk_size):
        chunk = scenes[i : i + chunk_size]
        chunk_idx = (i // chunk_size) + 1
        print(f"[01b_ScriptDoctor] Upgrading Block {chunk_idx}/{total_blocks} (Scenes {chunk[0]['scene_id']}–{chunk[-1]['scene_id']})...")

        block_rule = ""
        if chunk_idx == 1:
            block_rule = "HOOK CHECK: First 5 seconds must hit hard with curiosity/danger and crisp fast cuts."
        elif chunk_idx == 3:
            block_rule = (
                "CHASE ACTION CHECK: Ensure any chase/escape scene uses rapid 0.15s–1.2s `shots` cutting between "
                "`hero_running_panting`, `ghost_chasing_pursuit`, `hero_running_lookback`, and `ghost_flash_01s` "
                "with `panting_panic` emotion and `running_panting_chase` SFX!"
            )
        elif chunk_idx == total_blocks:
            block_rule = "CLIMAX & FINAL TWIST CHECK: Deliver maximum goosebumps twist + crisp 1-line outro."

        prompt = f"""
You are a Master Hindi Horror Script Doctor & Film Cut Editor.
Upgrade this block so it has ZERO boredom, sharp sudden emotional shifts, and exact story-timed `shots`!

CHECKLIST:
1. MULTI-VOICE ENGAGEMENT: Maintain ~65% expressive `"NARRATOR_MAIN"` + ~35% live spoken character dialogues (`HERO_*`, `SIDE_*`, `ELDER_*`, `GHOST_*`) so viewers NEVER get bored of one monotone voice!
2. SUDDEN EMOTIONAL SHIFTS: Use `hushed_dread` before a scare, then immediately hit `sudden_jolt`, `panting_panic`, or `shocked_shout` when danger strikes!
3. EXACT STORY-TIMED `shots` (0.1s / 0.5s / 1s / 3s): Never stay stuck on one boring static view during action or sudden moments! Split action lines into 2-4 fast `shots` using `"sec"` (e.g. `0.15` for flash, `0.9` for chase cut) or `"share"`.
4. CHASE REALISM: Whenever the ghost chases the hero, cut back and forth between `hero_running_panting` (face visible, breathing hard) and `ghost_chasing_pursuit`!
5. TORCH CHECK: `hold_torch` stays `false` unless hero is literally searching in darkness/power cut.
6. SAFE-ON: Original story, zero gore, zero self-harm.
7. {block_rule}

ALLOWED_VISUAL_BEATS: {ALLOWED_VISUAL_BEATS}
ALLOWED_BEAT_SFX: {ALLOWED_BEAT_SFX}
ALLOWED_EMOTIONS: {ALLOWED_EMOTIONS}

DRAFT SCENES TO UPGRADE:
{json.dumps(chunk, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "doctor_notes": "Short 1-line upgrade note",
  "scenes": [ ...upgraded scenes keeping exact structure & shots arrays... ]
}}
"""
        upgraded = None
        for attempt in range(3):
            try:
                raw = call_gemini(
                    prompt=prompt,
                    system_instruction="You are an elite Hindi horror script doctor and film editor. Return ONLY valid JSON.",
                    expect_json=True,
                    temperature=0.68,
                    max_output_tokens=24576,
                )
                parsed = parse_json_safely(raw)
                cand = parsed.get("scenes", [])
                if cand and len(cand) >= len(chunk) - 1:
                    upgraded = cand
                    print(f"[01b_ScriptDoctor] Block {chunk_idx} sharpened -> {parsed.get('doctor_notes', 'OK')}")
                    break
            except Exception as e:
                print(f"[01b_ScriptDoctor] Block {chunk_idx} retry {attempt+1}: {e}")
                time.sleep(5)

        polished_scenes.extend(upgraded if upgraded else chunk)
        time.sleep(2)

    total_words = 0
    for idx, sc in enumerate(polished_scenes, start=1):
        sc["scene_id"] = idx
        sc["hero_aware_of_ghost"] = bool(sc.get("hero_aware_of_ghost", False))
        sc["time_of_day"] = sc.get("time_of_day", "night")
        valid_dlgs = []
        for d in sc.get("dialogues", []):
            txt = (d.get("text") or "").strip()
            if not txt:
                continue
            vp = d.get("voice_profile", "NARRATOR_MAIN")
            d["voice_profile"] = vp if vp in ALLOWED_VOICE_PROFILES else "NARRATOR_MAIN"
            em = d.get("emotion", "chilling_suspense")
            d["emotion"] = em if em in ALLOWED_EMOTIONS else "chilling_suspense"
            d["shots"] = _normalize_shots(d, "old_hall_interior")
            d["visual_beat"] = d["shots"][0]["beat"]
            d["hold_torch"] = bool(d.get("hold_torch", False))
            sfx = d.get("sfx_sound", "")
            d["sfx_sound"] = sfx if sfx in ALLOWED_BEAT_SFX else ""
            d["sfx_pop_word"] = str(d.get("sfx_pop_word", "") or "")[:18]
            d["pause_after_ms"] = max(140, min(580, int(d.get("pause_after_ms", 230))))
            total_words += len(txt.split())
            valid_dlgs.append(d)
        sc["dialogues"] = valid_dlgs

    final_script = dict(draft)
    final_script["scenes"] = polished_scenes
    final_script["total_words"] = total_words
    final_script["estimated_minutes"] = round(total_words / 146.0, 1)
    final_script["double_checked_by_doctor"] = True

    out_path = WORK_DIR / "01b_final_script.json"
    out_path.write_text(json.dumps(final_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01b_ScriptDoctor] V4 DYNAMIC-CUT SCRIPT LOCKED -> {len(polished_scenes)} scenes, "
        f"{total_words} words (~{final_script['estimated_minutes']} min)."
    )
    return final_script


if __name__ == "__main__":
    polish_and_double_check_script()
