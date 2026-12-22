import json
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image

from agents.config import (
    WORK_DIR,
    OUTPUT_DIR,
    VIDEO_CONFIG,
    load_story_memory,
    call_gemini,
    parse_json_safely,
)


def _probe_video_stats(video_path: Path) -> dict:
    """Uses ffprobe to verify real duration, resolution, fps, and audio integrity."""
    cmd = [
        "ffprobe", "-v", "error",
        "-print_format", "json",
        "-show_format", "-show_streams",
        str(video_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    info = json.loads(out)

    v_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration", 0.0))

    fps = 0.0
    if v_stream and v_stream.get("r_frame_rate"):
        num, den = v_stream["r_frame_rate"].split("/")
        fps = round(float(num) / max(1.0, float(den)), 2)

    return {
        "has_video": v_stream is not None,
        "has_audio": a_stream is not None,
        "width": int(v_stream.get("width", 0)) if v_stream else 0,
        "height": int(v_stream.get("height", 0)) if v_stream else 0,
        "fps": fps,
        "duration_sec": round(dur, 2),
        "duration_min": round(dur / 60.0, 2),
        "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
    }


def _measure_average_screen_brightness(video_path: Path, duration_sec: float) -> float:
    """
    Samples 6 frames evenly across the final MP4 and measures average luminance (0-255)
    to guarantee the horror video is NEVER unwatchably pitch-black.
    """
    sample_dir = WORK_DIR / "_audit_samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    lumas = []

    for idx, frac in enumerate([0.10, 0.26, 0.44, 0.62, 0.78, 0.90], start=1):
        ts = max(1.0, duration_sec * frac)
        img_out = sample_dir / f"sample_{idx}.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{ts:.2f}",
                "-i", str(video_path),
                "-frames:v", "1",
                str(img_out),
            ],
            check=False,
        )
        if img_out.exists():
            arr = np.asarray(Image.open(img_out).convert("L"), dtype=np.float32)
            lumas.append(float(arr.mean()))

    return round(float(np.mean(lumas)), 2) if lumas else 0.0


def _auto_lift_brightness_if_too_dark(video_path: Path, avg_luma: float) -> float:
    """Emergency self-healing filter if screen luminance fell below minimum visibility floor."""
    min_floor = VIDEO_CONFIG["min_brightness_luma"]
    if avg_luma >= min_floor:
        return avg_luma

    print(
        f"[06_Auditor] Screen too dark (avg_luma={avg_luma} < {min_floor}). "
        "Applying automatic visibility recovery pass..."
    )
    fixed_tmp = OUTPUT_DIR / "final_horror_master_brightened.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video_path),
            "-vf", "eq=gamma=1.24:brightness=0.05:contrast=1.05",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(fixed_tmp),
        ],
        check=True,
    )
    fixed_tmp.replace(video_path)
    stats = _probe_video_stats(video_path)
    new_luma = _measure_average_screen_brightness(video_path, stats["duration_sec"])
    print(f"[06_Auditor] Brightness recovered -> new avg_luma={new_luma}/255")
    return new_luma


def run_monetization_and_quality_audit() -> dict:
    final_mp4 = OUTPUT_DIR / "final_horror_master.mp4"
    if not final_mp4.exists():
        raise FileNotFoundError("final_horror_master.mp4 missing! Run 05_cinema_mixer_master.py first.")

    script = json.loads((WORK_DIR / "01b_final_script.json").read_text(encoding="utf-8"))
    direction = json.loads((WORK_DIR / "02_direction_plan.json").read_text(encoding="utf-8"))
    memory = load_story_memory()

    print("[06_Auditor] Running 5-Point Quantum Monetization & Technical Audit...")

    # 1. Technical Stream & Duration Check
    tech = _probe_video_stats(final_mp4)
    blockers = []
    if not tech["has_video"] or not tech["has_audio"]:
        blockers.append("CRITICAL: Video ya audio stream missing hai.")
    if tech["duration_sec"] < 420:  # Less than 7 minutes fails long-form standard
        blockers.append(f"CRITICAL: Video duration sirf {tech['duration_min']} min hai (Long-form target 12+ min).")

    # 2. Screen Brightness / Visibility Verification (+ Auto Self-Heal)
    avg_luma = _measure_average_screen_brightness(final_mp4, tech["duration_sec"])
    avg_luma = _auto_lift_brightness_if_too_dark(final_mp4, avg_luma)
    tech["avg_luma_0_255"] = avg_luma
    if avg_luma < 26:
        blockers.append(f"CRITICAL: Screen abhi bhi bahut dark hai (luma={avg_luma}).")

    # 3. Uniqueness vs Past Channel Episodes (Reused Content Prevention)
    past_titles = [t.lower().strip() for t in memory.get("used_titles", [])]
    curr_title = script.get("title_hindi", "").lower().strip()
    is_duplicate_title = curr_title in past_titles
    if is_duplicate_title:
        blockers.append("CRITICAL: Title pichhle uploaded video se match ho raha hai.")

    # 4. True Story Labeling Verification
    if script.get("is_true_story") and "true story" not in curr_title:
        blockers.append("CRITICAL: True Story episode mein 'Based on True Story' title tag missing hai.")

    # 5. Deep AI Monetization, SAFE-ON & Retention Audit
    sample_lines = []
    for sc in script["scenes"]:
        for d in sc["dialogues"][:2]:
            sample_lines.append(f"[S{sc['scene_id']} {d['voice_profile']}] {d['text']}")

    prompt = f"""
Tum ek Senior YouTube Partner Program (YPP) Monetization Auditor aur Retention Critic ho.
Tumhe is AI-generated Hindi Horror episode ka strict audit karna hai taaki channel 100% safely monetize ho aur yellow-dollar / Reused Content strike kabhi na aaye.

TECHNICAL METRICS (VERIFIED):
{json.dumps(tech, ensure_ascii=False)}

MASTER DIRECTION CONFIG:
{json.dumps(direction.get('master_config', {}), ensure_ascii=False)}

HERO DNA: {json.dumps(script.get('hero_dna', {}), ensure_ascii=False)}
GHOST DNA: {json.dumps(script.get('ghost_dna', {}), ensure_ascii=False)}
PAST CHANNEL TITLES (Must NOT repeat): {memory.get('used_titles', [])[-15:]}

SCRIPT SAMPLE ACROSS ALL SCENES:
{chr(10).join(sample_lines[:45])}

CHECK THESE 6 CRITERIA STRICTLY:
1. SAFE-ON ADVERTISER FRIENDLY: No graphic gore, no self-harm/suicide, no hate speech, no defamation.
2. REUSED CONTENT PROTECTION: Original story, fresh plot twists, multi-character audio-drama + custom 24fps animation (NOT lazy slideshow).
3. GHOST & HERO CONSISTENCY: Ghost DNA and Hero identity remain consistent throughout.
4. HUMAN PSYCHOLOGY & RETENTION: Strong hook, easy Hindi, engaging pacing, memorable twists.
5. TRUE STORY ACCURACY: If is_true_story=true, clearly tagged 'Based on True Story' and respectful.
6. YOUTUBE AI DISCLOSURE: Confirm 'containsSyntheticMedia' disclosure should be enabled during upload.

Return ONLY valid JSON:
{{
  "overall_score": 92,
  "safe_on_pass": true,
  "uniqueness_pass": true,
  "ghost_consistency_pass": true,
  "retention_quality_score": 91,
  "policy_warnings": [],
  "strengths": ["Point 1", "Point 2"],
  "youtube_synthetic_disclosure_required": true,
  "auditor_verdict_hindi": "Short clear verdict in Hindi"
}}
"""
    raw = call_gemini(
        prompt=prompt,
        system_instruction="You are a strict YouTube monetization compliance auditor. Return ONLY valid JSON.",
        expect_json=True,
        temperature=0.35,
    )
    ai_audit = parse_json_safely(raw)

    overall_score = int(ai_audit.get("overall_score", 0))
    approved = (
        len(blockers) == 0
        and overall_score >= 85
        and bool(ai_audit.get("safe_on_pass", False))
        and bool(ai_audit.get("uniqueness_pass", False))
    )

    report = {
        "approved_for_upload": approved,
        "overall_score": overall_score,
        "technical_metrics": tech,
        "critical_blockers": blockers,
        "ai_audit": ai_audit,
    }

    report_path = WORK_DIR / "06_audit_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    status_str = "APPROVED FOR YOUTUBE UPLOAD" if approved else "REJECTED / NEEDS FIX"
    print(
        f"[06_Auditor] RESULT: {status_str} | Score: {overall_score}/100 | "
        f"Duration: {tech['duration_min']} min | Brightness Luma: {avg_luma}/255"
    )
    if blockers:
        print(f"[06_Auditor] Blockers: {blockers}")
    return report


if __name__ == "__main__":
    run_monetization_and_quality_audit()
