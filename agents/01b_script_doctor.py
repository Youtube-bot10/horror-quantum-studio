import json
import time
from agents.config import (
    WORK_DIR,
    VIDEO_CONFIG,
    VOICE_CAST_PROFILES,
    call_gemini,
    parse_json_safely,
)


def polish_and_double_check_script() -> dict:
    draft_path = WORK_DIR / "01a_draft_script.json"
    if not draft_path.exists():
        raise FileNotFoundError("01a_draft_script.json missing! Run 01a_story_writer.py first.")

    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    scenes = draft.get("scenes", [])
    polished_scenes = []

    print(
        f"[01b_ScriptDoctor] Double-Checking & Upgrading {len(scenes)} scenes "
        f"(Current words: {draft.get('total_words', 0)})..."
    )

    # Process in chunks of 5 scenes so the doctor gives deep cinematic attention without truncation
    chunk_size = 5
    need_expansion = draft.get("total_words", 0) < VIDEO_CONFIG["min_script_words"]

    for i in range(0, len(scenes), chunk_size):
        chunk = scenes[i : i + chunk_size]
        chunk_idx = (i // chunk_size) + 1
        print(f"[01b_ScriptDoctor] Reviewing Block {chunk_idx} (Scenes {chunk[0]['scene_id']}–{chunk[-1]['scene_id']})...")

        expansion_instruction = (
            "IMPORTANT: Draft thoda chhota hai. Har scene mein 2-3 gripping psychological details aur "
            "natural character dialogues badhao taaki final video 15+ minute ka zabardast long-form bane!"
            if need_expansion
            else "Length acchi hai; pacing ko razor-sharp aur high-retention rakho."
        )

        prompt = f"""
Tum Writer #2 ho — "Quantum Script Doctor & Audience Retention Master".
Tumhara kaam Writer #1 ke draft ka DOUBLE-CHECK aur UPGRADE karna hai.

FIXED STORY LOCKS (MUST NOT BREAK):
- Hero DNA: {json.dumps(draft['hero_dna'], ensure_ascii=False)}
- Ghost DNA (MUST STAY 100% IDENTICAL IN EVERY SCENE): {json.dumps(draft['ghost_dna'], ensure_ascii=False)}
- Planned Twists: {json.dumps(draft['plot_twists'], ensure_ascii=False)}

QUALITY CHECKLIST (UPGRADE EVERY SINGLE SCENE):
1. EASY & GRIPPING HINDI: Agar koi shabd mushkil, artificial ya AI-jaisa lage, use aasan, asli bolchaal ki Devanagari Hindi mein badlo.
2. ZERO BOREDOM: Har scene ke end mein aisa psychological hook ya tension ho ki viewer agla scene dekhe bina na reh sake.
3. CHARACTER AUTHENTICITY: Jab Hero, dost ya bhoot bole toh unki bhasha aur emotion bilkul asli insaan/atma jaise lagein (Storyteller se alag andaaz).
4. GHOST CONSISTENCY: Agar kisi scene mein bhoot ka roop Ghost DNA se alag likha gaya ho, toh turant theek karo.
5. MONETIZATION SAFE-ON: Koi bhi graphic khoon-kharaba, suicide, ya YouTube yellow-dollar trigger shabd (jaise hatya ka ghinona varnan) hata kar psychological fear mein badlo.
6. {expansion_instruction}

DRAFT SCENES TO UPGRADE:
{json.dumps(chunk, ensure_ascii=False)}

Return ONLY valid JSON with the exact upgraded list:
{{
  "doctor_notes": "Short 1-line note on what you improved in this block",
  "scenes": [ ...exact same scene structure with upgraded dialogues and visual_action_summary... ]
}}
"""
        upgraded_chunk = None
        for attempt in range(3):
            try:
                raw = call_gemini(
                    prompt=prompt,
                    system_instruction="You are an elite Hindi thriller/horror script editor. Return ONLY valid JSON preserving every required field.",
                    expect_json=True,
                    temperature=0.72,
                    max_output_tokens=8192,
                )
                parsed = parse_json_safely(raw)
                cand = parsed.get("scenes", [])
                if cand and len(cand) >= len(chunk) - 1:
                    upgraded_chunk = cand
                    print(f"[01b_ScriptDoctor] Block {chunk_idx} upgraded -> {parsed.get('doctor_notes', 'OK')}")
                    break
            except Exception as e:
                print(f"[01b_ScriptDoctor] Block {chunk_idx} retry {attempt+1}: {e}")
                time.sleep(5)

        # Fallback safely to original chunk if doctor API call fails
        polished_scenes.extend(upgraded_chunk if upgraded_chunk else chunk)
        time.sleep(2)

    # Recalculate stats & sanitize voice profiles
    total_words = 0
    for idx, sc in enumerate(polished_scenes, start=1):
        sc["scene_id"] = idx
        valid_dialogues = []
        for d in sc.get("dialogues", []):
            txt = (d.get("text") or "").strip()
            if not txt:
                continue
            vp = d.get("voice_profile", "NARRATOR_FEMALE")
            if vp not in VOICE_CAST_PROFILES:
                vp = "NARRATOR_FEMALE"
            d["voice_profile"] = vp
            d["pause_after_ms"] = int(d.get("pause_after_ms", 420))
            d["emotion"] = d.get("emotion", "tense")
            total_words += len(txt.split())
            valid_dialogues.append(d)
        sc["dialogues"] = valid_dialogues

    final_script = dict(draft)
    final_script["scenes"] = polished_scenes
    final_script["total_words"] = total_words
    final_script["estimated_minutes"] = round(total_words / 138.0, 1)
    final_script["double_checked_by_doctor"] = True

    out_path = WORK_DIR / "01b_final_script.json"
    out_path.write_text(json.dumps(final_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01b_ScriptDoctor] FINAL SCRIPT LOCKED -> {len(polished_scenes)} scenes, "
        f"{total_words} words (~{final_script['estimated_minutes']} min)."
    )
    return final_script


if __name__ == "__main__":
    polish_and_double_check_script()
