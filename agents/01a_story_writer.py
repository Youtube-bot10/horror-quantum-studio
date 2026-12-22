import json
import time
from agents.config import (
    WORK_DIR,
    VIDEO_CONFIG,
    VOICE_CAST_PROFILES,
    call_gemini,
    parse_json_safely,
)

ACTS_BLUEPRINT = [
    {
        "act_number": 1,
        "act_name": "HOOK_AND_ENTRY",
        "scene_range": (1, 5),
        "target_words": 650,
        "goal": (
            "Pehle 15 second mein psychological hook daalo jisse viewer ruk jaaye. "
            "Hero ki aam zindagi, uski majboori aur us sunsaan jagah pahunchne ka kaaran dikhao. "
            "Pehli baar ajeeb aahat ya chhota sa sanket mile, par abhi bhoot poori tarah saamne na aaye."
        ),
    },
    {
        "act_number": 2,
        "act_name": "ESCALATION_AND_WARNING",
        "scene_range": (6, 10),
        "target_words": 650,
        "goal": (
            "Raat gehri hoti jaati hai. Supporting character (dost / chowkidar / bujurg) se ajeeb chetavani milti hai. "
            "Hero ko lagta hai sab veham hai, par tabhi bhoot ki signature aawaz aur pehli dhundhli jhalak dikhti hai. "
            "Har 45 second mein ek naya suspense sawaal (micro-cliffhanger) chhodo."
        ),
    },
    {
        "act_number": 3,
        "act_name": "MIDPOINT_TWIST_AND_TRAP",
        "scene_range": (11, 15),
        "target_words": 700,
        "goal": (
            "MIDPOINT TWIST reveal karo! Jo hero samajh raha tha, sach usse bilkul alag nikalta hai. "
            "Bahar nikalne ka rasta band ho jaata hai ya mausam bigad jaata hai. "
            "Bhoot (same fixed Ghost DNA) saamne aata hai aur uski darawni aawaz mein pehla bada samvad hota hai."
        ),
    },
    {
        "act_number": 4,
        "act_name": "CLIMAX_TWIST_AND_HAUNTING_END",
        "scene_range": (16, 20),
        "target_words": 700,
        "goal": (
            "Asli dardnak ya chaunka dene wala sach (backstory_truth) khulta hai. "
            "Peak horror encounter hota hai, aur jab viewer ko lage sab theek ho gaya, tab AAKHIRI CLIMAX TWIST aata hai "
            "jo pure episode ka matlab badal de. End mein female storyteller ek chilling aakhiri sawaal chhodti hai."
        ),
    },
]


def _build_cast_guide(brief: dict) -> str:
    hero = brief["hero_dna"]
    ghost = brief["ghost_dna"]
    supports = brief.get("supporting_characters", [])

    # Detect likely hero voice profile
    hero_name = hero.get("name", "Manoj")
    hero_voice = "HERO_FEMALE" if hero_name.endswith(("a", "i", "ee", "ita", "ya")) and hero_name.lower() not in ("aditya", "shiva", "krishna", "surya", "arya") else "HERO_MALE"

    lines = [
        f'- "NARRATOR_FEMALE" : Storyteller (Mysterious, expressive female narrator explaining atmosphere, inner fear & transitions)',
        f'- "{hero_voice}" : {hero_name} (Main Hero — Age {hero.get("age")}, {hero.get("occupation")})',
    ]
    for sc in supports:
        vp = sc.get("voice_profile", "SIDE_MALE")
        if vp not in VOICE_CAST_PROFILES:
            vp = "SIDE_MALE"
        lines.append(f'- "{vp}" : {sc.get("name", "Shyam")} ({sc.get("role", "Supporting")})')

    ghost_voice = ghost.get("gender_voice", "GHOST_FEMALE")
    if ghost_voice not in ("GHOST_FEMALE", "GHOST_MALE"):
        ghost_voice = "GHOST_FEMALE"
    lines.append(f'- "{ghost_voice}" : {ghost.get("entity_name", "Atma")} (The Ghost / Supernatural Entity)')
    return "\n".join(lines)


def write_master_script() -> dict:
    brief_path = WORK_DIR / "00_episode_brief.json"
    if not brief_path.exists():
        raise FileNotFoundError("00_episode_brief.json missing! Run 00_true_story_researcher.py first.")

    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    cast_guide = _build_cast_guide(brief)
    all_scenes = []
    story_so_far_summary = "Kahani abhi shuru ho rahi hai."

    print(f"[01a_Writer] Writing 4-Act Long-Form Psychological Horror Script: {brief['title_hindi']}")

    for act in ACTS_BLUEPRINT:
        s_start, s_end = act["scene_range"]
        print(f"[01a_Writer] Writing Act {act['act_number']}/4 ({act['act_name']}, Scenes {s_start}-{s_end})...")

        prompt = f"""
Tum Bharat ke #1 Psychological Horror Screenplay & Audio-Drama Writer ho.
Tumhe YouTube ke 15+ minute long-form horror video ke liye ACT {act['act_number']} ({act['act_name']}) likhna hai.

EPISODE BRIEF:
- Title: {brief['title_hindi']}
- True Story Episode?: {brief.get('is_true_story', False)}
- Real Facts (weave naturally if true story): {brief.get('real_facts_summary', [])}
- Location: {brief['setting_location']}
- Weather & Night: {brief['era_and_weather']}
- Hero DNA (NEVER CHANGE): {json.dumps(brief['hero_dna'], ensure_ascii=False)}
- Ghost DNA (STRICT LOCK — APPEARANCE NEVER CHANGES): {json.dumps(brief['ghost_dna'], ensure_ascii=False)}
- Planned Twists: {json.dumps(brief['plot_twists'], ensure_ascii=False)}

ALLOWED SPEAKERS & VOICE PROFILES (ONLY USE THESE EXACT voice_profile KEYS):
{cast_guide}

STORY SO FAR SUMMARY:
{story_so_far_summary}

ACT {act['act_number']} MISSION:
{act['goal']}

STRICT WRITING RULES (HUMAN PSYCHOLOGY + MONETIZATION SAFE-ON):
1. Pure Devanagari Hindi mein likho (bolchaal ki aasan, dilchasp aur sidhe samajh aane wali Hindi — koi bhaari-bharkam kitabi shabd nahi).
2. Ek second bhi boring nahi hona chahiye: har scene mein tension, curiosity ya twist badhna chahiye.
3. Har scene mein kam se kam 6 se 9 dialogue/narration lines hon (kul milakar is Act mein kam se kam {act['target_words']} Hindi shabd hone chahiye).
4. Storyteller (NARRATOR_FEMALE) kahani aur dar ka mahaul sunayegi, aur jab Hero ({brief['hero_dna']['name']}), dost ya bhoot bole, toh UNKE ASLI DIALOGUE unke khud ke `voice_profile` se aayenge (jaise film ya audio-drama mein hota hai).
5. SAFE-ON RULE: Khoon-kharaba, gore, atmahatya (suicide), ya ghinoni hinsa bilkul mat likho. Dar sirf mahaul, suspense, aawazon aur psychological shock se paida karo.
6. Exact {s_end - s_start + 1} scenes banao (scene_id {s_start} se {s_end} tak).

Return ONLY valid JSON:
{{
  "act_number": {act['act_number']},
  "act_summary_for_next_act": "2-3 sentence summary of what just happened so Act {act['act_number'] + 1} continues seamlessly",
  "scenes": [
    {{
      "scene_id": {s_start},
      "act": {act['act_number']},
      "scene_title": "Short English/Hindi scene slug",
      "location_detail": "Exact spot inside the setting (e.g. foggy village path / creaking veranda / dim corridor)",
      "visual_action_summary": "Continuous moving action happening on screen (NOT a frozen photo — describe hero walking, breathing, turning, lantern moving, fog drifting, ghost subtly appearing)",
      "ghost_present": false,
      "ghost_visibility": "none | distant_shadow | partial_peek | full_reveal",
      "emotion_intensity": 4,
      "dialogues": [
        {{
          "speaker_name": "Storyteller",
          "voice_profile": "NARRATOR_FEMALE",
          "emotion": "mysterious | calm | tense | scared | whisper | urgent | eerie_ghost",
          "pause_after_ms": 450,
          "text": "Natural spoken Hindi line in Devanagari..."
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
                    system_instruction="You are a master Hindi horror screenplay writer. Output ONLY valid JSON. Every Hindi line must be vivid, natural Devanagari Hindi.",
                    expect_json=True,
                    temperature=0.88,
                    max_output_tokens=8192,
                )
                parsed = parse_json_safely(raw)
                if parsed.get("scenes") and len(parsed["scenes"]) >= 3:
                    act_data = parsed
                    break
            except Exception as e:
                print(f"[01a_Writer] Act {act['act_number']} attempt {attempt+1} retry due to: {e}")
                time.sleep(5)

        if not act_data:
            raise RuntimeError(f"Failed to generate Act {act['act_number']} after 3 retries.")

        all_scenes.extend(act_data["scenes"])
        story_so_far_summary = (
            story_so_far_summary
            + f"\nAct {act['act_number']}: "
            + act_data.get("act_summary_for_next_act", "")
        )
        time.sleep(2)

    # Re-index scene_ids sequentially 1..N and compute word count
    total_words = 0
    for idx, scene in enumerate(all_scenes, start=1):
        scene["scene_id"] = idx
        for d in scene.get("dialogues", []):
            total_words += len(d.get("text", "").split())
            if d.get("voice_profile") not in VOICE_CAST_PROFILES:
                d["voice_profile"] = "NARRATOR_FEMALE"

    draft_script = {
        "title_hindi": brief["title_hindi"],
        "is_true_story": brief.get("is_true_story", False),
        "true_story_key": brief.get("true_story_key"),
        "hero_dna": brief["hero_dna"],
        "supporting_characters": brief.get("supporting_characters", []),
        "ghost_dna": brief["ghost_dna"],
        "setting_location": brief["setting_location"],
        "era_and_weather": brief["era_and_weather"],
        "plot_twists": brief["plot_twists"],
        "total_words": total_words,
        "estimated_minutes": round(total_words / 138.0, 1),
        "scenes": all_scenes,
    }

    out_path = WORK_DIR / "01a_draft_script.json"
    out_path.write_text(json.dumps(draft_script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[01a_Writer] Draft Complete -> {len(all_scenes)} scenes, {total_words} words "
        f"(~{draft_script['estimated_minutes']} min)."
    )
    return draft_script


if __name__ == "__main__":
    write_master_script()
