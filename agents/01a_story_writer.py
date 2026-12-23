import json
import time
from agents.config import (
    WORK_DIR,
    VOICE_CAST_PROFILES,
    call_gemini,
    parse_json_safely,
)

ACTS_BLUEPRINT = [
    {
        "act_number": 1,
        "act_name": "STORY_INTRO_AND_CHILLING_ENTRY",
        "scene_range": (1, 5),
        "target_words": 680,
        "goal": (
            "SCENE 1 MUST BE A PROPER STORYTELLER INTRO! Viewer ko pehle se kahani nahi pata hai, isliye Scene 1 mein "
            "female storyteller (NARRATOR_FEMALE) seedhe darshak se baat kare: pehle 10 second ka psychological horror sawaal/hook, "
            "phir saaf aur aasan Hindi mein bataye ki 'Aaj hum aapko ek aisi khaufnak ghatna ki kahani sunane ja rahe hain jahan...' "
            "(agar True Story ho toh bataye ki yeh sacchi ghatna par aadharit hai), aur Scene 1 ke end mein bole: "
            "'Toh chaliye... shuru karte hain aaj ki yeh khaufnak kahani.' "
            "Scenes 2-5 mein hero us jagah pahunchta hai, shuru se hi mahol mein ajeeb ghabrahat aur suspense hota hai, "
            "halki aahat sunai deti hai, par abhi hero ne bhoot ko dekha NAHI hai (hero_aware_of_ghost = false)."
        ),
    },
    {
        "act_number": 2,
        "act_name": "CREEPING_FEAR_AND_WARNING",
        "scene_range": (6, 10),
        "target_words": 680,
        "goal": (
            "Mahol aur darawna hota jaata hai. Supporting character (dost / chowkidar / bujurg) khud darte hue ajeeb chetavani deta hai. "
            "Hero ko andar se darr lagne lagta hai (dialogue mein ghabrahat, tez saans, shak dikhe — flat mat likho!). "
            "Bhoot ki signature aawaz aati hai aur bhoot sirf hero ki PEETH KE PEECHE ya door se chhup kar jhankta hai "
            "(hero_aware_of_ghost = false rahe jab tak hero use seedha dekh na le!)."
        ),
    },
    {
        "act_number": 3,
        "act_name": "MIDPOINT_TWIST_AND_FIRST_CONFRONTATION",
        "scene_range": (11, 15),
        "target_words": 720,
        "goal": (
            "MIDPOINT TWIST reveal karo! Bahar nikalne ka rasta band ho jaata hai ya light jhilmilati hai. "
            "Is Act mein pehli baar Hero aur Bhoot ka aamna-samna hota hai (hero_aware_of_ghost = true). "
            "Jab hero bhoot ko dekhe toh uski aawaz KAAMPNE lage, haklana ('क... कौन हो तुम?!', 'नहीं... दूर हटो!'), "
            "aur narrator bhi khud sihar kar darte hue mahaul sunaye!"
        ),
    },
    {
        "act_number": 4,
        "act_name": "CLIMAX_TWIST_AND_HAUNTING_OUTRO",
        "scene_range": (16, 20),
        "target_words": 720,
        "goal": (
            "Asli chaukane wala sach (backstory_truth) khulta hai. Peak horror encounter ke baad jab lage sab khatam hua, "
            "tab FINAL MIND-BLOWING TWIST aata hai. "
            "SCENE 20 (FINAL SCENE) MUST HAVE A PROPER OUTRO: Kahani ka aakhiri khaufnak anjaam sunane ke baad "
            "female storyteller darshak se seedha ek sihran bhara sawaal pooche ('Kya aap kabhi aisi jagah akele rukna chahenge? "
            "Comment mein zaroor batayein, aur agli aisi hi khaufnak kahani ke liye channel ko subscribe karein...')."
        ),
    },
]


def _build_cast_guide(brief: dict) -> str:
    hero = brief["hero_dna"]
    ghost = brief["ghost_dna"]
    supports = brief.get("supporting_characters", [])

    hero_name = hero.get("name", "Manoj")
    hero_voice = (
        "HERO_FEMALE"
        if hero_name.endswith(("a", "i", "ee", "ita", "ya"))
        and hero_name.lower() not in ("aditya", "shiva", "krishna", "surya", "arya")
        else "HERO_MALE"
    )

    lines = [
        '- "NARRATOR_FEMALE" : Storyteller (Expressive, suspenseful, feeling real chills & fear while narrating)',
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

    print(f"[01a_Writer] Writing 4-Act High-Emotion Horror Script: {brief['title_hindi']}")

    for act in ACTS_BLUEPRINT:
        s_start, s_end = act["scene_range"]
        print(f"[01a_Writer] Writing Act {act['act_number']}/4 ({act['act_name']}, Scenes {s_start}-{s_end})...")

        prompt = f"""
Tum Bharat ke #1 YouTube Horror Storyteller aur Emotional Screenplay Writer ho.
Tumhe 15+ minute long-form Hindi horror video ke liye ACT {act['act_number']} ({act['act_name']}) likhna hai.

EPISODE BRIEF:
- Title: {brief['title_hindi']}
- True Story Episode?: {brief.get('is_true_story', False)}
- Real Facts: {brief.get('real_facts_summary', [])}
- Location: {brief['setting_location']}
- Weather & Night: {brief['era_and_weather']}
- Hero DNA: {json.dumps(brief['hero_dna'], ensure_ascii=False)}
- Ghost DNA (NEVER CHANGES): {json.dumps(brief['ghost_dna'], ensure_ascii=False)}
- Planned Twists: {json.dumps(brief['plot_twists'], ensure_ascii=False)}

ALLOWED SPEAKERS & VOICE PROFILES:
{cast_guide}

STORY SO FAR:
{story_so_far_summary}

ACT {act['act_number']} MISSION:
{act['goal']}

CRITICAL HUMAN-EMOTION & LOGIC RULES:
1. SIMPLE, GRIPPING HINDI: Bhasha bilkul aasan aur sidhi samajh aane wali Devanagari Hindi ho (koi uljha hua ya bhaari shabd nahi, ek second bhi boring nahi).
2. REAL FEAR IN EVERY VOICE:
   - Characters seedhe flat line mat padhein! Jab darr ya shak ho, toh bolne mein haklana ('क... कौन है वहाँ?!', 'रुक... रुको!'), tez saans, chhote ghabraye hue vakya aur asli darr dikhao!
   - Storyteller (NARRATOR_FEMALE) bhi aise sunaye jaise use khud dar lag raha ho — suspense pauses ('...') aur chilling emotional tone ke saath!
3. LOGICAL VISUAL AWARENESS (`hero_aware_of_ghost`):
   - Agar hero abhi aahat dhoondh raha hai ya use bhoot dikha NAHI hai, toh `hero_aware_of_ghost: false` rakho (taaki camera bhoot ko hero ke saamne khada na dikhaye!).
   - Sirf tabhi `hero_aware_of_ghost: true` rakho jab hero sach mein bhoot ko dekh kar chauk/dar jaaye.
4. ALLOWED EMOTIONS (choose the most vivid one per line):
   `chilling_suspense` | `nervous` | `trembling_fear` | `breathless_panic` | `shocked_shout` | `whisper` | `eerie_ghost` | `calm_mystery`
5. SAFE-ON RULE: Zero graphic gore, zero suicide, pure psychological & supernatural chills.
6. Exact {s_end - s_start + 1} scenes (scene_id {s_start} to {s_end}), 6-9 lines per scene (~{act['target_words']} Hindi words).

Return ONLY valid JSON:
{{
  "act_number": {act['act_number']},
  "act_summary_for_next_act": "2-3 sentence summary for next act",
  "scenes": [
    {{
      "scene_id": {s_start},
      "act": {act['act_number']},
      "scene_title": "Short title",
      "location_detail": "Exact clear spot (e.g. dimly lit old wooden hallway / moonlit village lane)",
      "visual_action_summary": "Continuous moving action on screen",
      "ghost_present": false,
      "hero_aware_of_ghost": false,
      "ghost_visibility": "none | behind_hero_back | distant_shadow | partial_peek | full_faceoff",
      "emotion_intensity": 5,
      "dialogues": [
        {{
          "speaker_name": "Storyteller",
          "voice_profile": "NARRATOR_FEMALE",
          "emotion": "chilling_suspense",
          "pause_after_ms": 480,
          "text": "Natural emotional Devanagari Hindi line..."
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
                    system_instruction="You are a master Hindi horror screenplay writer. Output ONLY valid JSON. Do not use unescaped double quotes inside Hindi text.",
                    expect_json=True,
                    temperature=0.86,
                    max_output_tokens=24576,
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
        story_so_far_summary += f"\nAct {act['act_number']}: {act_data.get('act_summary_for_next_act', '')}"
        time.sleep(2)

    total_words = 0
    for idx, scene in enumerate(all_scenes, start=1):
        scene["scene_id"] = idx
        scene["hero_aware_of_ghost"] = bool(scene.get("hero_aware_of_ghost", False))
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
        "estimated_minutes": round(total_words / 136.0, 1),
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
