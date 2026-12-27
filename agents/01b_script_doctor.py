import json
import time
from agents.config import (
    WORK_DIR,
    call_gemini,
    parse_json_safely,
)
from agents.01a_story_writer import (
    ALLOWED_VISUAL_BEATS,
    ALLOWED_BEAT_SFX,
    ALLOWED_VOICE_PROFILES,
)


def polish_and_double_check_script() -> dict:
    draft_path = WORK_DIR / "01a_draft_script.json"
    if not draft_path.exists():
        raise FileNotFoundError("01a_draft_script.json missing! Run 01a_story_writer.py first.")

    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    scenes = draft.get("scenes", [])
    polished_scenes = []

    print(
        f"[01b_ScriptDoctor] Inspecting Originality, Hybrid Voice Flow & Visual Sync for {len(scenes)} scenes "
        f"(Words: {draft.get('total_words', 0)})..."
    )

    chunk_size = 5
    total_blocks = (len(scenes) + chunk_size - 1) // chunk_size

    for i in range(0, len(scenes), chunk_size):
        chunk = scenes[i : i + chunk_size]
        chunk_idx = (i // chunk_size) + 1
        print(f"[01b_ScriptDoctor] Polishing Block {chunk_idx}/{total_blocks} (Scenes {chunk[0]['scene_id']}–{chunk[-1]['scene_id']})...")

        block_rule = ""
        if chunk_idx == 1:
            block_rule = (
                "OPENING HOOK CHECK: Make sure Scene 1 grabs attention within the first 5 seconds with high curiosity "
                "(no slow boring warmup) and establishes the exact story location visually."
            )
        elif chunk_idx == total_blocks:
            block_rule = (
                "CLIMAX & OUTRO CHECK: Make sure the final twist hits hard, leaves genuine goosebumps, "
                "and closes with a short natural narrator outro (1-2 lines)."
            )

        prompt = f"""
You are an Original Hindi Horror Script Doctor & Pacing Editor.
Review and upgrade this script block so it feels addictive, emotional, original, and visually accurate.

UPGRADE CHECKLIST:
1. HYBRID VOICE BALANCE: Ensure ~70-75% smooth gripping narration by `"NARRATOR_MAIN"` and ~25-30% natural live character dialogues (`HERO_MALE/FEMALE`, `SIDE_MALE/FEMALE`, `ELDER_MALE/FEMALE`, `GHOST_*`) at tense/emotional moments! Do NOT make it 100% monotone monologue, and do NOT make dialogues sound robotic.
2. ZERO BORING LINES: Tighten any slow or repetitive sentence into crisp, natural bolchaal Devanagari Hindi (10-22 words per line).
3. REAL FEAR & TWISTS: Characters should sound genuinely uneasy, surprised, or frightened—never flat.
4. EXACT STORY-MATCHED VISUALS: Verify every line's `visual_beat` (from {ALLOWED_VISUAL_BEATS}) matches what the line actually describes (e.g., village -> bungalow -> interior -> close-up).
5. TORCH LOGIC: `hold_torch` MUST be `false` unless there is an actual power cut or dark room/stairs search.
6. SFX TIMING: Keep `sfx_sound` (from {ALLOWED_BEAT_SFX}) only on sharp horror/action beats.
7. SAFE-ON: Original story, zero gore, zero self-harm.
8. {block_rule}

DRAFT SCENES TO UPGRADE:
{json.dumps(chunk, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "doctor_notes": "Short 1-line summary of improvements",
  "scenes": [ ...upgraded scenes preserving all fields... ]
}}
"""
        upgraded = None
        for attempt in range(3):
            try:
                raw = call_gemini(
                    prompt=prompt,
                    system_instruction="You are an elite original Hindi horror script doctor. Return ONLY valid JSON.",
                    expect_json=True,
                    temperature=0.68,
                    max_output_tokens=24576,
                )
                parsed = parse_json_safely(raw)
                cand = parsed.get("scenes", [])
                if cand and len(cand) >= len(chunk) - 1:
                    upgraded = cand
                    print(f"[01b_ScriptDoctor] Block {chunk_idx} upgraded -> {parsed.get('doctor_notes', 'OK')}")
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
            d["emotion"] = d.get("emotion", "chilling_suspense")
            vb = d.get("visual_beat", "old_hall_interior")
            d["visual_beat"] = vb if vb in ALLOWED_VISUAL_BEATS else "old_hall_interior"
            d["hold_torch"] = bool(d.get("hold_torch", False))
            sfx = d.get("sfx_sound", "")
            d["sfx_sound"] = sfx if sfx in ALLOWED_BEAT_SFX else ""
            d["sfx_pop_word"] = str(d.get("sfx_pop_word", "") or "")[:18]
            d["pause_after_ms"] = max(160, min(620, int(d.get("pause_after_ms", 250))))
            total_words += len(txt.split())
            valid_dlgs.append(d)
        sc["dialogues"] = valid_dlgs

    final_script = dict(draft)
    final_script["scenes"] = polished_scenes
    final_script["total_words"] = total_words
    final_script["estimated_minutes"] = round(total_words / 145.0, 1)
    final_script["double_checked_by_doctor"] = True

    out_path = WORK_DIR / "01b_final_script.json"
    out_path.write_text(json.dumps(final_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01b_ScriptDoctor] ORIGINAL HYBRID SCRIPT LOCKED -> {len(polished_scenes)} scenes, "
        f"{total_words} words (~{final_script['estimated_minutes']} min)."
    )
    return final_script


if __name__ == "__main__":
    polish_and_double_check_script()
