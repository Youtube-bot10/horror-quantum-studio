import json
import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from agents.config import (
    WORK_DIR,
    OUTPUT_DIR,
    call_gemini,
    parse_json_safely,
)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for fp in FONT_CANDIDATES:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _fmt_chapter_time(sec: float) -> str:
    total = int(max(0, sec))
    m, s = divmod(total, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _build_chapters(script: dict, timeline: dict) -> str:
    """Generates accurate YouTube timestamps from real rendered scene lengths."""
    act_labels = {
        1: "शुरुआत और अनजान रास्ता",
        2: "खौफ़नाक चेतावनी और पहली आहट",
        3: "असली ट्विस्ट और भयानक जाल",
        4: "रोंगटे खड़े करने वाला सच (क्लाइमैक्स)",
    }
    scene_act_map = {int(s["scene_id"]): int(s.get("act", 1)) for s in script.get("scenes", [])}
    seen_acts = set()
    chapters = ["00:00 कहानी की शुरुआत"]
    cursor = 0.0

    for sc in timeline.get("scenes", []):
        sid = int(sc["scene_id"])
        act = scene_act_map.get(sid, 1)
        if act not in seen_acts and act > 1:
            seen_acts.add(act)
            chapters.append(f"{_fmt_chapter_time(cursor)} {act_labels.get(act, f'भाग {act}')}")
        cursor += float(sc.get("duration_sec", 0.0))

    return "\n".join(chapters)


def generate_seo_package(script: dict, timeline: dict) -> dict:
    """Generates high-CTR YouTube title, Hindi description, tags & short thumbnail hook."""
    chapters_str = _build_chapters(script, timeline)
    is_true = bool(script.get("is_true_story", False))

    prompt = f"""
Tum YouTube India ke #1 Horror Channel SEO Strategist ho.
Is long-form Hindi horror video ke liye High-CTR Metadata banao:

EPISODE TITLE IDEA: {script['title_hindi']}
IS TRUE STORY?: {is_true}
LOCATION: {script.get('setting_location', '')}
HERO: {script.get('hero_dna', {}).get('name', '')}
TWIST HOOK: {script.get('plot_twists', {}).get('opening_hook_15s', '')}
DURATION: {timeline.get('total_minutes', 15)} minutes

RULES:
1. `youtube_title`: Max 92 characters. Catchy Hindi/Hinglish horror title. Agar IS TRUE STORY true hai toh title mein "(Based on True Story)" zaroor rakho!
2. `thumbnail_hook_text`: Sirf 2-4 bade, chhote aur impact wale English/Hinglish words (jaise "RAAT 2 BAJE", "WOH DARWAZA", "ASLI SACH", "BHOOTIA HAVELI") jo thumbnail par door se padhe ja sakein.
3. `description_body`: 2 engaging Hindi paragraphs bina climax spoil kiye + viewer engagement question (comment prompt) + polite disclaimer that visuals & voices are creatively crafted with AI for horror storytelling entertainment.
4. `tags`: 15 high-search Hindi horror YouTube tags.

Return ONLY valid JSON:
{{
  "youtube_title": "...",
  "thumbnail_hook_text": "...",
  "description_body": "...",
  "tags": ["hindi horror story", "bhootiya kahani", "..."]
}}
"""
    raw = call_gemini(
        prompt=prompt,
        system_instruction="Output strictly valid JSON.",
        expect_json=True,
        temperature=0.72,
    )
    seo = parse_json_safely(raw)

    title = (seo.get("youtube_title") or script["title_hindi"]).strip()
    if is_true and "true story" not in title.lower():
        title = f"{title[:72]} | Based on True Story"
    title = title[:98]

    full_desc = (
        f"{seo.get('description_body', '').strip()}\n\n"
        f"⏱️ कहानी के हिस्से (Chapters):\n{chapters_str}\n\n"
        f"📌 नोट: यह कहानी मनोरंजन और रहस्य के लिए क्रिएटिव AI एनिमेशन व वॉइस आर्ट से बनाई गई है।\n"
        f"#HindiHorrorStory #HorrorKahani #BhootiyaKahani #ScaryStoriesHindi"
        + (" #BasedOnTrueStory #RealHorrorStory" if is_true else "")
    )

    seo["youtube_title"] = title
    seo["full_description"] = full_desc[:4900]
    seo["tags"] = [str(t)[:40] for t in seo.get("tags", ["hindi horror story", "horror story in hindi"])][:18]
    return seo


def create_high_ctr_thumbnail(video_path: Path, script: dict, timeline: dict, seo: dict) -> Path:
    """
    Extracts the most atmospheric ghost-present moment from the rendered master video
    and crafts a crisp 1280x720 high-CTR YouTube horror thumbnail.
    """
    # Pick timestamp from a high-intensity ghost scene (preferably Act 3 or 4)
    ghost_ids = {
        int(s["scene_id"])
        for s in script.get("scenes", [])
        if s.get("ghost_present") or int(s.get("emotion_intensity", 0)) >= 7
    }
    cursor = 0.0
    target_ts = max(5.0, float(timeline.get("total_duration_sec", 60.0)) * 0.65)
    for sc in timeline.get("scenes", []):
        sid = int(sc["scene_id"])
        dur = float(sc.get("duration_sec", 20.0))
        if sid in ghost_ids and sid >= 8:
            target_ts = cursor + dur * 0.55
            break
        cursor += dur

    raw_frame = WORK_DIR / "_thumb_raw.png"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{target_ts:.2f}",
            "-i", str(video_path),
            "-frames:v", "1",
            str(raw_frame),
        ],
        check=True,
    )

    img = Image.open(raw_frame).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    # Enhance pop & clarity for small mobile YouTube feeds
    img = ImageEnhance.Brightness(img).enhance(1.16)
    img = ImageEnhance.Contrast(img).enhance(1.22)
    img = ImageEnhance.Color(img).enhance(1.18)

    overlay = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Bottom cinematic dark gradient strip for readable bold hook text
    for y in range(470, 720):
        alpha = int(((y - 470) / 250.0) * 215)
        draw.line([(0, y), (1280, y)], fill=(5, 7, 12, alpha))

    # Subtle crimson cinema border frame
    draw.rectangle([(10, 10), (1270, 710)], outline=(195, 32, 42, 210), width=6)

    # Optional red badge for Weekly Real-Story Episodes
    if script.get("is_true_story"):
        badge_font = _load_font(30)
        draw.rounded_rectangle([(38, 36), (455, 96)], radius=10, fill=(185, 20, 32, 245))
        draw.text((58, 48), "BASED ON TRUE STORY", font=badge_font, fill=(255, 255, 255, 255))

    # Bold high-CTR hook text at bottom-left
    hook_txt = (seo.get("thumbnail_hook_text") or "RAAT KA SACH").upper()[:26]
    big_font = _load_font(86)
    tx, ty = 48, 575
    # Heavy black drop shadow + bright gold/white pop
    for dx, dy in [(-4, -4), (4, -4), (-4, 4), (4, 4), (0, 6)]:
        draw.text((tx + dx, ty + dy), hook_txt, font=big_font, fill=(0, 0, 0, 240))
    draw.text((tx, ty), hook_txt, font=big_font, fill=(255, 214, 72, 255))

    final_img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    thumb_path = OUTPUT_DIR / "thumbnail.jpg"
    final_img.save(thumb_path, format="JPEG", quality=93, optimize=True)
    print(f"[07_Uploader] High-CTR Thumbnail saved -> {thumb_path.name}")
    return thumb_path


def _get_youtube_client():
    client_id = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip()

    if not (client_id and client_secret and refresh_token):
        return None

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def publish_to_youtube() -> dict:
    final_mp4 = OUTPUT_DIR / "final_horror_master.mp4"
    if not final_mp4.exists():
        raise FileNotFoundError("final_horror_master.mp4 not found!")

    script = json.loads((WORK_DIR / "01b_final_script.json").read_text(encoding="utf-8"))
    timeline = json.loads((WORK_DIR / "03_audio_timeline.json").read_text(encoding="utf-8"))
    audit = json.loads((WORK_DIR / "06_audit_report.json").read_text(encoding="utf-8"))

    if not audit.get("approved_for_upload"):
        raise RuntimeError("Monetization Auditor did NOT approve this episode. Aborting upload!")

    seo = generate_seo_package(script, timeline)
    thumb_path = create_high_ctr_thumbnail(final_mp4, script, timeline, seo)

    seo_out = OUTPUT_DIR / "youtube_seo_ready.json"
    seo_out.write_text(json.dumps(seo, ensure_ascii=False, indent=2), encoding="utf-8")

    youtube = _get_youtube_client()
    if youtube is None:
        print(
            "[07_Uploader] YouTube API Secrets abhi set nahi hain (YOUTUBE_CLIENT_ID / SECRET / REFRESH_TOKEN).\n"
            "[07_Uploader] Video + Thumbnail + SEO JSON 'workspace/output/' mein ready hain — "
            "GitHub Actions Artifacts se download karein ya Secrets add karke auto-upload chalu karein!"
        )
        return {
            "uploaded": False,
            "mode": "ARTIFACT_ONLY_NO_SECRETS",
            "title": seo["youtube_title"],
            "thumbnail": str(thumb_path),
        }

    privacy = os.getenv("YOUTUBE_PRIVACY_STATUS", "public").strip().lower()
    if privacy not in ("public", "unlisted", "private"):
        privacy = "public"

    body = {
        "snippet": {
            "title": seo["youtube_title"],
            "description": seo["full_description"],
            "tags": seo["tags"],
            "categoryId": "24",  # Entertainment
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,  # Official YouTube AI disclosure for monetization safety
        },
    }

    print(f"[07_Uploader] Uploading to YouTube ({privacy.upper()}): {seo['youtube_title']} ...")
    media = MediaFileUpload(str(final_mp4), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)

    try:
        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                print(f"    -> Upload progress: {int(status.progress() * 100)}%")
    except Exception as e:
        # Fallback if YouTube API rejects containsSyntheticMedia field on older API schemas
        if "containsSyntheticMedia" in str(e):
            print("[07_Uploader] Retrying upload without containsSyntheticMedia schema field...")
            body["status"].pop("containsSyntheticMedia", None)
            media = MediaFileUpload(str(final_mp4), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
            request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    print(f"    -> Upload progress: {int(status.progress() * 100)}%")
        else:
            raise

    video_id = response.get("id")
    print(f"[07_Uploader] VIDEO PUBLISHED! URL: https://www.youtube.com/watch?v={video_id}")

    # Upload custom High-CTR thumbnail
    try:
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(thumb_path), mimetype="image/jpeg"),
        ).execute()
        print("[07_Uploader] Custom High-CTR Thumbnail uploaded successfully!")
    except Exception as te:
        print(f"[07_Uploader] Thumbnail upload warning (verify channel phone if needed): {te}")

    result = {
        "uploaded": True,
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": seo["youtube_title"],
        "privacy": privacy,
    }
    (OUTPUT_DIR / "upload_receipt.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    publish_to_youtube()
