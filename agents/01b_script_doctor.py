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
        f"[01b_ScriptDoctor] Double-Checking Emotions, Intro/Outro & Logic for {len(scenes)} scenes "
        f"(Current words: {draft.get('total_words', 0)})..."
    )

    chunk_size = 5
    need_expansion = draft.get("total_words", 0) < VIDEO_CONFIG["min_script_words"]
    total_blocks = (len(scenes) + chunk_size - 1) // chunk_size

    for i in range(0, len(scenes), chunk_size):
        chunk = scenes[i : i + chunk_size]
        chunk_idx = (i // chunk_size) + 1
        print(f"[01b_ScriptDoctor] Reviewing Block {chunk_idx}/{total_blocks} (Scenes {chunk[0]['scene_id']}–{chunk[-1]['scene_id']})...")

        special_block_rule = ""
        if chunk_idx == 1:
            special_block_rule = (
                "MANDATORY INTRO CHECK (SCENE 1): Confirm ki Scene 1 mein Storyteller pehle viewer ko "
                "saaf aur aasan Hindi mein bataye ki aaj kis khaufnak ghatna/kahani ko dekhne ja rahe hain, "
                "aur 'Toh chaliye, shuru karte hain...' se kahani start kare! Koi confuse karne wali shuruat nahi."
            )
        elif chunk_idx == total_blocks:
            special_block_rule = (
                "MANDATORY OUTRO CHECK (LAST SCENE): Confirm ki aakhiri scene mein jabardast twist ke baad "
                "Storyteller ka haunting closing sawaal aur audience engagement outro zaroor ho!"
            )

        expansion_instruction = (
            "Draft thoda chhota hai — har scene mein 2-3 gripping emotional dialogues aur suspense lines badhao taaki video 15+ min ka bane."
            if need_expansion
            else "Length acchi hai; pacing ko razor-sharp, emotional aur bina bore kiye rakho."
        )

        prompt = f"""
Tum Writer #2 ho — "Emotional Horror Script Doctor & Logic Inspector".
Tumhara kaam Writer #1 ke draft ko DOUBLE-CHECK aur UPGRADE karna hai.

FIXED LOCKS:
- Hero DNA: {json.dumps(draft['hero_dna'], ensure_ascii=False)}
- Ghost DNA (100% CONSISTENT): {json.dumps(draft['ghost_dna'], ensure_ascii=False)}
- Twists: {json.dumps(draft['plot_twists'], ensure_ascii=False)}

STRICT UPGRADE CHECKLIST:
1. NO ROBOTIC FLAT LINES: Agar kisi bhi character (ya Storyteller) ki line aisi lage jaise bina dare padh raha ho, use turant REAL FEAR mein badlo — haklana ('क... कौन है?!'), tez ghabrahat, sihran, aur suspense pauses ('...') daalo!
2. ALWAYS FEELS LIKE HORROR: Pehle scene se aakhiri scene tak lagna chahiye ki ek khaufnak kahani chal rahi hai, bhale hi bhoot abhi saamne na aaya ho.
3. EASY TO UNDERSTAND HINDI: Mushkil kitabi shabd hatao; sidhi, dilchasp aur bolchaal ki Hindi rakho.
4. VISUAL LOGIC CHECK (`hero_aware_of_ghost`): Agar hero dhoondh raha hai ya anjaan hai, toh `hero_aware_of_ghost: false` rakho! Sirf aamne-samne dekhne par `true` rakho.
5. SAFE-ON: Zero gore/blood-bath/suicide.
6. {special_block_rule}
7. {expansion_instruction}

DRAFT SCENES TO UPGRADE:
{json.dumps(chunk, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "doctor_notes": "Short 1-line summary of emotional & logic upgrades",
  "scenes": [ ...exact same scene structure with upgraded dialogues, emotions & hero_aware_of_ghost... ]
}}
"""
        upgraded_chunk = None
        for attempt in range(3):
            try:
                raw = call_gemini(
                    prompt=prompt,
                    system_instruction="You are an elite Hindi horror script doctor. Return ONLY valid JSON without unescaped quotes.",
                    expect_json=True,
                    temperature=0.72,
                    max_output_tokens=24576,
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

        polished_scenes.extend(upgraded_chunk if upgraded_chunk else chunk)
        time.sleep(2)

    total_words = 0
    for idx, sc in enumerate(polished_scenes, start=1):
        sc["scene_id"] = idx
        sc["hero_aware_of_ghost"] = bool(sc.get("hero_aware_of_ghost", False))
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
            d["emotion"] = d.get("emotion", "chilling_suspense")
            total_words += len(txt.split())
            valid_dialogues.append(d)
        sc["dialogues"] = valid_dialogues

    final_script = dict(draft)
    final_script["scenes"] = polished_scenes
    final_script["total_words"] = total_words
    final_script["estimated_minutes"] = round(total_words / 136.0, 1)
    final_script["double_checked_by_doctor"] = True

    out_path = WORK_DIR / "01b_final_script.json"
    out_path.write_text(json.dumps(final_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01b_ScriptDoctor] FINAL EMOTIONAL SCRIPT LOCKED -> {len(polished_scenes)} scenes, "
        f"{total_words} words (~{final_script['estimated_minutes']} min)."
    )
    return final_script


if __name__ == "__main__":
    polish_and_double_check_script()
