import json
import random
import urllib.parse
from datetime import datetime, timezone
import requests

from agents.config import (
    call_gemini,
    parse_json_safely,
    load_story_memory,
    WORK_DIR,
)

# Curated verified real haunted / eerie historical locations & folklore seeds
# The bot researches deep historical facts live from Wikipedia API (100% Free, No API Key)
REAL_STORY_SEEDS = [
    {"key": "bhangarh_fort", "wiki": "Bhangarh Fort", "region": "Alwar, Rajasthan, India"},
    {"key": "kuldhara_village", "wiki": "Kuldhara", "region": "Jaisalmer, Rajasthan, India"},
    {"key": "dumas_beach", "wiki": "Dumas Beach", "region": "Surat, Gujarat, India"},
    {"key": "dow_hill_kurseong", "wiki": "Kurseong", "region": "Darjeeling, West Bengal, India"},
    {"key": "shaniwar_wada", "wiki": "Shaniwar Wada", "region": "Pune, Maharashtra, India"},
    {"key": "gp_block_meerut", "wiki": "Meerut", "region": "Meerut, Uttar Pradesh, India"},
    {"key": "begunkodor_station", "wiki": "Begunkodor railway station", "region": "Purulia, West Bengal, India"},
    {"key": "lamb_dehar_mines", "wiki": "Mussoorie", "region": "Mussoorie, Uttarakhand, India"},
    {"key": "savoy_hotel_mussoorie", "wiki": "Savoy Hotel, Mussoorie", "region": "Mussoorie, Uttarakhand, India"},
    {"key": "d_souza_chawl_mumbai", "wiki": "Mahim", "region": "Mumbai, Maharashtra, India"},
    {"key": "jatinga_assam", "wiki": "Jatinga", "region": "Dima Hasao, Assam, India"},
    {"key": "aokigahara_japan", "wiki": "Aokigahara", "region": "Mount Fuji, Japan"},
    {"key": "poveglia_italy", "wiki": "Poveglia", "region": "Venice, Italy"},
    {"key": "nh33_ranchi_highway", "wiki": "National Highway 33 (India, old numbering)", "region": "Jharkhand, India"},
    {"key": "tunnel_33_shimla", "wiki": "Barog", "region": "Himachal Pradesh, India"},
    {"key": "ramoji_film_city_folklore", "wiki": "Nizam of Hyderabad", "region": "Hyderabad, India"},
    {"key": "mukesh_mills_mumbai", "wiki": "Colaba", "region": "Mumbai, Maharashtra, India"},
    {"key": "rabindra_sarobar_metro", "wiki": "Rabindra Sarobar metro station", "region": "Kolkata, West Bengal, India"},
]


def should_run_true_story(memory: dict) -> bool:
    """Guarantees at least 1 deeply researched True-Story episode every 7 days."""
    last_date_str = memory.get("last_true_story_date")
    if not last_date_str:
        return True  # Start strong or guarantee weekly true story from week 1
    try:
        last_dt = datetime.fromisoformat(last_date_str)
        days_since = (datetime.now(timezone.utc) - last_dt).days
        return days_since >= 7
    except Exception:
        return True


def fetch_wikipedia_deep_dossier(page_title: str) -> str:
    """Fetches detailed factual history & context from Wikipedia REST/Action API for free."""
    headers = {"User-Agent": "HorrorQuantumStudioBot/2.0 (Educational Folklore Research)"}
    try:
        params = {
            "action": "query",
            "prop": "extracts",
            "explaintext": True,
            "exsectionformat": "plain",
            "titles": page_title,
            "format": "json",
            "redirects": 1,
        }
        url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
        r = requests.get(url, headers=headers, timeout=25)
        if r.status_code == 200:
            pages = r.json().get("query", {}).get("pages", {})
            for _, page_data in pages.items():
                extract = page_data.get("extract", "")
                if extract:
                    return extract[:6500]  # Deep factual context for the story writers
    except Exception as e:
        print(f"[Researcher] Wikipedia fetch warning for {page_title}: {e}")
    return ""


def generate_episode_brief() -> dict:
    """
    Decides whether today's episode is a Weekly Real-Story Research episode
    or a Fresh Original Psychological Horror concept, avoiding ALL past themes.
    """
    memory = load_story_memory()
    is_true_story = should_run_true_story(memory)

    used_titles = memory.get("used_titles", [])[-25:]
    used_locations = memory.get("used_locations", [])[-25:]
    used_twists = memory.get("used_twists", [])[-25:]
    used_keys = set(memory.get("used_true_story_keys", []))

    if is_true_story:
        print("[00_Researcher] Weekly True-Story Mode ACTIVATED! Researching real haunted case...")
        available = [s for s in REAL_STORY_SEEDS if s["key"] not in used_keys]
        if not available:
            # All seeds exhausted — let AI discover a fresh real-world folklore location
            available = REAL_STORY_SEEDS
        chosen = random.choice(available)
        wiki_facts = fetch_wikipedia_deep_dossier(chosen["wiki"])

        prompt = f"""
Tum ek Master Investigative Horror Researcher ho jo YouTube Hindi Horror Channel ke liye "Based on True Story" episode ka deep research dossier taiyaar karta hai.

CHOSEN REAL LOCATION / CASE: {chosen['wiki']} ({chosen['region']})
VERIFIED PUBLIC HISTORICAL CONTEXT:
{wiki_facts if wiki_facts else "Use well-known verified regional history and documented folklore of this location without fabricating fake news dates."}

ALREADY USED (DO NOT REPEAT):
- Titles: {used_titles}
- Twists: {used_twists}

TASK:
Is real jagah aur uske itihas/lok-katha par aadharit ek behad romanchak, relatable, aur psychological horror episode ka Research Brief banao.
- Title mein "Based on True Story" zaroor shamil hona chahiye (natural Hinglish/Hindi mein, click-worthy par misleading nahi).
- Hero ek aam Bharatiya insaan ho jisse viewer turant relate kar sake (saaf naam, umr, pesha, kapde, aur ek khas aadat).
- Bhoot / supernatural shakti ka ek hi pakka visual roop (Ghost DNA) fix karo jo pure video mein na badle.
- 3 layered twists plan karo (Act 1 mystery, Mid-point shock, Climax mind-blowing truth).
- Monetization SAFE-ON rakho (no gore, no suicide, no real living person defamation).

Return ONLY valid JSON with exact schema:
{{
  "is_true_story": true,
  "true_story_key": "{chosen['key']}",
  "title_hindi": "Hindi/Hinglish viral title ending with (Based on True Story)",
  "real_facts_summary": ["Fact 1", "Fact 2", "Fact 3", "Fact 4"],
  "setting_location": "Exact atmospheric location name and sensory details",
  "era_and_weather": "Time of night, season, weather details",
  "hero_dna": {{
    "name": "Simple relatable Indian name (e.g. Manoj / Aarav / Kavita)",
    "age": 26,
    "occupation": "Relatable job (e.g. night-shift engineer, surveyor, delivery rider, journalist)",
    "outfit_fixed": "Exact fixed outfit & colors for visual consistency",
    "prop_fixed": "Fixed prop like brass kerosene lantern or heavy flashlight",
    "personality_trait": "Relatable human habit or emotional motivation"
  }},
  "supporting_characters": [
    {{
      "name": "Character name",
      "role": "Friend / Watchman / Local Elder",
      "voice_profile": "SIDE_MALE or ELDER_MALE or SIDE_FEMALE",
      "outfit_fixed": "Fixed outfit description"
    }}
  ],
  "ghost_dna": {{
    "entity_name": "Eerie memorable name/identity",
    "gender_voice": "GHOST_FEMALE or GHOST_MALE",
    "fixed_appearance": "Exact consistent visual appearance (height, silhouette, dress color, hair, eyes, aura) that NEVER changes across scenes",
    "signature_sound": "Specific recurring sound before appearance (e.g. wet anklets, ticking watch, whispering wind)",
    "backstory_truth": "Deep emotional/tragic historical mystery behind the haunting"
  }},
  "plot_twists": {{
    "opening_hook_15s": "Psychological hook in first 15 seconds that traps attention",
    "midpoint_twist": "Unexpected turn at minute 7-8",
    "climax_twist": "Mind-bending final twist that makes viewer rethink the whole story"
  }},
  "core_emotion": "Mystery + chills + human empathy"
}}
"""
    else:
        print("[00_Researcher] Original Psychological Horror Mode ACTIVATED! Crafting 100% unique concept...")
        prompt = f"""
Tum ek World-Class Indian Horror Concept Architect ho. Tumhe ek bilkul naya, 100% original Hindi horror story brief banana hai jo YouTube par 15+ minute tak viewer ko ek second bhi bore na hone de.

STRICT UNIQUENESS RULE — DO NOT REPEAT ANY OF THESE:
- Past Titles: {used_titles}
- Past Locations: {used_locations}
- Past Twists: {used_twists}

CREATIVE RULES:
1. Setting bilkul fresh Bharatiya mahaul ho (jaise: purana pahadi dak-bangla, sunsaan railway crossing, nadi kinare ka band mill, raat ki last bus, purana hostel wing, chhota gaon ka kuaan, ya barish wala jungle highway) — pichhle locations se alag!
2. Hero aam insaan ho jisse har viewer khud ko jod sake.
3. Bhoot ka roop (Ghost DNA) bilkul unique aur pure video mein ek hi sthir (consistent) ho.
4. Kahani mein twist par twist ho aur bhasha behad aasan, samajhne layak aur dilchasp ho.
5. SAFE-ON monetization rules follow karein (no gore/blood-bath, pure psychological & supernatural fear).

Return ONLY valid JSON with exact schema:
{{
  "is_true_story": false,
  "true_story_key": null,
  "title_hindi": "High-CTR mysterious Hindi/Hinglish title (no clickbait lies)",
  "real_facts_summary": [],
  "setting_location": "Fresh atmospheric Indian location with rich visual details",
  "era_and_weather": "Night time, weather (mist/rain/winter fog/storm)",
  "hero_dna": {{
    "name": "Relatable Indian name",
    "age": 25,
    "occupation": "Relatable profession",
    "outfit_fixed": "Exact fixed clothes & color for consistent animation",
    "prop_fixed": "Brass lantern / LED torch / old umbrella",
    "personality_trait": "Human trait that makes audience care"
  }},
  "supporting_characters": [
    {{
      "name": "Character 2 name",
      "role": "Friend / Caretaker / Villager",
      "voice_profile": "SIDE_MALE or ELDER_MALE or SIDE_FEMALE",
      "outfit_fixed": "Fixed outfit description"
    }}
  ],
  "ghost_dna": {{
    "entity_name": "Unique memorable ghostly identity",
    "gender_voice": "GHOST_FEMALE or GHOST_MALE",
    "fixed_appearance": "Exact consistent visual design across all scenes",
    "signature_sound": "Recurring haunting sound cue",
    "backstory_truth": "Deep tragic/shocking secret driving the plot"
  }},
  "plot_twists": {{
    "opening_hook_15s": "Gripping 15-second psychological hook",
    "midpoint_twist": "Shocking midpoint reversal",
    "climax_twist": "Unforgettable final twist"
  }},
  "core_emotion": "Suspense + psychological fear + curiosity"
}}
"""

    raw = call_gemini(
        prompt=prompt,
        system_instruction="Output strictly valid JSON in clean UTF-8. Hindi text should be natural Devanagari or clean Hinglish where requested.",
        expect_json=True,
        temperature=0.92,
    )
    brief = parse_json_safely(raw)

    # Guarantee "Based on True Story" tag in title when in True Story mode
    if brief.get("is_true_story") and "true story" not in brief.get("title_hindi", "").lower():
        brief["title_hindi"] = f"{brief['title_hindi']} | Based on True Story"

    brief_path = WORK_DIR / "00_episode_brief.json"
    brief_path.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[00_Researcher] Saved Episode Brief -> {brief['title_hindi']}")
    return brief


if __name__ == "__main__":
    generate_episode_brief()
