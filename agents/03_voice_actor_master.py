import asyncio
import json
import math
import re
import subprocess
import wave
import time
from pathlib import Path
import numpy as np
import requests
import edge_tts

from agents.config import (
    WORK_DIR,
    AUDIO_DIR,
    VIDEO_CONFIG,
)

# ==============================================================================
# YOUR CHANNEL'S SIGNATURE VOICE CAST (HYBRID: EXPRESSIVE HOST + LIVE CHARACTERS)
# Change "female" to "male" anytime if you want a male main narrator instead
# ==============================================================================
MAIN_NARRATOR_GENDER = "female"

def _build_cast_presets() -> dict:
    if MAIN_NARRATOR_GENDER == "male":
        narrator = {"voice": "hi-IN-MadhurNeural", "rate": "+1%", "pitch": "-2Hz", "fx": "studio_host"}
    else:
        narrator = {"voice": "hi-IN-SwaraNeural",  "rate": "+0%", "pitch": "-2Hz", "fx": "studio_host"}

    return {
        "NARRATOR_MAIN":   narrator,
        "NARRATOR_FEMALE": {"voice": "hi-IN-SwaraNeural",  "rate": "+0%",  "pitch": "-2Hz",  "fx": "studio_host"},
        "HERO_MALE":       {"voice": "hi-IN-MadhurNeural", "rate": "+3%",  "pitch": "+1Hz",  "fx": "clean_character"},
        "HERO_FEMALE":     {"voice": "hi-IN-SwaraNeural",  "rate": "+3%",  "pitch": "+3Hz",  "fx": "clean_character"},
        "SIDE_MALE":       {"voice": "hi-IN-MadhurNeural", "rate": "+0%",  "pitch": "-5Hz",  "fx": "deep_character"},
        "SIDE_FEMALE":     {"voice": "hi-IN-SwaraNeural",  "rate": "+4%",  "pitch": "+6Hz",  "fx": "clean_character"},
        "ELDER_MALE":      {"voice": "hi-IN-MadhurNeural", "rate": "-8%",  "pitch": "-9Hz",  "fx": "elder_character"},
        "ELDER_FEMALE":    {"voice": "hi-IN-SwaraNeural",  "rate": "-9%",  "pitch": "-6Hz",  "fx": "elder_character"},
        "GHOST_FEMALE":    {"voice": "hi-IN-SwaraNeural",  "rate": "-13%", "pitch": "-7Hz",  "fx": "ghost_echo"},
        "GHOST_MALE":      {"voice": "hi-IN-MadhurNeural", "rate": "-14%", "pitch": "-12Hz", "fx": "ghost_echo"},
    }

CAST_PRESETS = _build_cast_presets()

# Dynamic emotional shifts — creates REAL suddenness, hushed suspense & breathless panic (NO robotic buzz!)
EMOTION_SHIFTS = {
    "calm_mystery":      {"rate_delta": -1, "pitch_delta": -1, "pre_silence": 0.0,  "gasp": False},
    "hushed_dread":      {"rate_delta": -7, "pitch_delta": -3, "pre_silence": 0.14, "gasp": False},
    "chilling_suspense": {"rate_delta": -4, "pitch_delta": -1, "pre_silence": 0.06, "gasp": False},
    "sudden_jolt":       {"rate_delta": +9, "pitch_delta": +3, "pre_silence": 0.22, "gasp": True},
    "nervous":           {"rate_delta": +4, "pitch_delta": +2, "pre_silence": 0.0,  "gasp": False},
    "trembling_fear":    {"rate_delta": +5, "pitch_delta": +3, "pre_silence": 0.08, "gasp": True},
    "panting_panic":     {"rate_delta": +11,"pitch_delta": +4, "pre_silence": 0.05, "gasp": True},
    "shocked_shout":     {"rate_delta": +10,"pitch_delta": +5, "pre_silence": 0.16, "gasp": True},
    "whisper":           {"rate_delta": -8, "pitch_delta": -3, "pre_silence": 0.12, "gasp": False},
    "eerie_ghost":       {"rate_delta": -9, "pitch_delta": -4, "pre_silence": 0.18, "gasp": False},
}


def _shift_param(base: str, delta: int, unit: str, lo: int, hi: int) -> str:
    try:
        val = int(base.replace(unit, "").strip())
    except Exception:
        val = 0
    return f"{max(lo, min(hi, val + delta)):+d}{unit}"


def _clean_tts_text(text: str) -> str:
    """Sanitizes text so Edge-TTS never drops connection (code 1006) on odd symbols/emojis."""
    s = str(text or "")
    # Remove markdown & control/emoji characters that break Edge-TTS SSML
    s = re.sub(r"[*_`~#<>\[\]{}|\\]", " ", s)
    s = "".join(ch for ch in s if ord(ch) < 0x10000)
    # Replace repeated dots/dashes with smooth spoken pause commas
    s = re.sub(r"\.{2,}|…+", ", ", s)
    s = re.sub(r"—|--+", ", ", s)
    s = re.sub(r"[\"'“”‘’]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _split_chunks(text: str, max_len: int = 140) -> list[str]:
    words = text.split()
    chunks, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_len:
            cur = f"{cur} {w}".strip()
        else:
            if cur:
                chunks.append(cur)
            cur = w
    if cur:
        chunks.append(cur)
    return chunks or [text[:max_len]]


def _fallback_google_tts(text: str, out_mp3: Path) -> bool:
    """Emergency zero-crash Hindi TTS backup if Microsoft Edge-TTS rate-limits an IP."""
    try:
        chunks = _split_chunks(text, max_len=140)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
            "Referer": "https://translate.google.com/",
        }
        buf = bytearray()
        for ch in chunks:
            r = requests.get(
                "https://translate.google.com/translate_tts",
                params={"ie": "UTF-8", "client": "tw-ob", "tl": "hi", "q": ch},
                headers=headers,
                timeout=25,
            )
            if r.status_code == 200 and len(r.content) > 250:
                buf.extend(r.content)
            else:
                return False
            time.sleep(0.25)
        if len(buf) > 400:
            out_mp3.write_bytes(bytes(buf))
            return True
    except Exception as e:
        print(f"    [TTS Backup] Google TTS note: {e}")
    return False


async def _synthesize_edge_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    clean_text = _clean_tts_text(text)
    if not clean_text:
        clean_text = "कहानी आगे बढ़ती है।"

    alt_voice = "hi-IN-MadhurNeural" if voice == "hi-IN-SwaraNeural" else "hi-IN-SwaraNeural"
    attempts = [
        (voice, rate, pitch, 2),
        (voice, rate, pitch, 5),
        (voice, "+0%", "+0Hz", 8),
        (alt_voice, "+0%", "+0Hz", 12),
        (voice, "+0%", "+0Hz", 15),
    ]

    last_err = None
    for idx, (v, r, p, backoff) in enumerate(attempts, start=1):
        try:
            out_mp3.unlink(missing_ok=True)
            communicate = edge_tts.Communicate(text=clean_text, voice=v, rate=r, pitch=p)
            await asyncio.wait_for(communicate.save(str(out_mp3)), timeout=45)
            if out_mp3.exists() and out_mp3.stat().st_size > 400:
                return
        except Exception as e:
            last_err = e
            print(f"    [03_VoiceStudio] Edge-TTS glitch (try {idx}/5 on {v}): {str(e)[:90]} -> retrying in {backoff}s...")
            await asyncio.sleep(backoff)

    # Final emergency backup so a temporary Microsoft 1006 drop NEVER kills the episode!
    print("    [03_VoiceStudio] Switching this line to emergency Hindi TTS backup to keep episode running...")
    if _fallback_google_tts(clean_text, out_mp3):
        return

    raise RuntimeError(f"All TTS engines failed after retries: {last_err}")


def _apply_clean_cinema_eq(raw_mp3: Path, processed_wav: Path, fx_mode: str, emotion: str) -> None:
    trim = (
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB,"
        "areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB,areverse"
    )

    extra = ""
    if emotion in ("whisper", "hushed_dread"):
        extra = ",highpass=f=220,lowpass=f=4400,volume=0.92"
    elif emotion in ("sudden_jolt", "shocked_shout", "panting_panic"):
        extra = ",equalizer=f=2600:t=q:w=1.3:g=2.8,volume=1.06"

    if fx_mode == "ghost_echo":
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=170,lowpass=f=4600,"
            "aecho=0.8:0.86:70|155:0.30|0.18,"
            "acompressor=threshold=-16dB:ratio=2.8:attack=10:release=140,"
            "loudnorm=I=-15.5:TP=-1.5:LRA=9"
        )
    elif fx_mode == "elder_character":
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=75,lowpass=f=5200,equalizer=f=150:t=q:w=1.2:g=3.0,"
            "aecho=0.8:0.88:34:0.10" + extra + ","
            "acompressor=threshold=-16dB:ratio=2.6:attack=12:release=150,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
    elif fx_mode == "deep_character":
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=70,equalizer=f=145:t=q:w=1.1:g=3.2,equalizer=f=3000:t=q:w=1.4:g=1.8,"
            "aecho=0.8:0.87:28:0.09" + extra + ","
            "acompressor=threshold=-16dB:ratio=2.5:attack=10:release=140,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
    elif fx_mode == "clean_character":
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=85,equalizer=f=220:t=q:w=1.2:g=1.6,equalizer=f=3200:t=q:w=1.4:g=2.0,"
            "aecho=0.8:0.87:24:0.08" + extra + ","
            "acompressor=threshold=-16dB:ratio=2.5:attack=10:release=140,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
    else:
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=70,equalizer=f=165:t=q:w=1.1:g=3.0,"
            "equalizer=f=450:t=q:w=1.3:g=-1.2,"
            "equalizer=f=3400:t=q:w=1.4:g=2.2" + extra + ","
            "acompressor=threshold=-16dB:ratio=2.5:attack=10:release=140,"
            "loudnorm=I=-14.8:TP=-1.5:LRA=9"
        )

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mp3),
            "-af", af,
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
            str(processed_wav),
        ],
        check=True,
    )


def _synth_sharp_breath(sr: int = 44100, seed: int = 1, heavy: bool = False) -> np.ndarray:
    """Subtle natural human gasp / panting inhale before sudden panic or chase lines."""
    dur = 0.22 if heavy else 0.16
    n = int(dur * sr)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)
    k1 = np.ones(11, dtype=np.float32) / 11.0
    k2 = np.ones(48, dtype=np.float32) / 48.0
    breath = np.convolve(noise, k1, mode="same") - np.convolve(noise, k2, mode="same")
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    env = (np.sin(np.pi * t) ** 1.5) * (0.14 if heavy else 0.08)
    gap = np.zeros(int(0.04 * sr), dtype=np.float32)
    return np.concatenate([(breath * env).astype(np.float32), gap])


def _expand_line_shots(shots: list, start_sec: float, end_sec: float, hold_torch: bool) -> list[dict]:
    """
    Converts a dialogue line's `shots` list (supporting exact `sec` like 0.1s / 0.15s / 1.0s
    AND proportional `share`) into exact sub-second timestamps!
    """
    total_dur = max(0.15, end_sec - start_sec)
    if not shots:
        return [{"start_sec": round(start_sec, 3), "end_sec": round(end_sec, 3), "beat": "old_hall_interior", "hold_torch": hold_torch}]

    fixed_total = sum(float(s["sec"]) for s in shots if "sec" in s)
    share_items = [s for s in shots if "sec" not in s]

    scale_fixed = 1.0
    if fixed_total > total_dur * 0.92 and share_items:
        scale_fixed = (total_dur * 0.72) / max(0.1, fixed_total)
    elif fixed_total > total_dur:
        scale_fixed = total_dur / max(0.1, fixed_total)

    allocated_fixed = sum(float(s["sec"]) * scale_fixed for s in shots if "sec" in s)
    remaining = max(0.0, total_dur - allocated_fixed)
    share_sum = sum(max(0.05, float(s.get("share", 1.0))) for s in share_items) or 1.0

    raw_durs = []
    for s in shots:
        if "sec" in s:
            raw_durs.append(max(0.10, float(s["sec"]) * scale_fixed))
        else:
            w = max(0.05, float(s.get("share", 1.0)))
            raw_durs.append(max(0.10, remaining * (w / share_sum)))

    dur_sum = sum(raw_durs)
    if dur_sum < total_dur:
        raw_durs[-1] += (total_dur - dur_sum)

    result = []
    cur = start_sec
    for idx, (s, d_sec) in enumerate(zip(shots, raw_durs)):
        nxt = end_sec if idx == len(shots) - 1 else min(end_sec, cur + d_sec)
        result.append(
            {
                "start_sec": round(cur, 3),
                "end_sec": round(nxt, 3),
                "beat": s.get("beat", "old_hall_interior"),
                "hold_torch": hold_torch,
            }
        )
        cur = nxt
    return result


def _read_wav_pcm(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        return samples, sr


def _write_wav_pcm(path: Path, samples: np.ndarray, sr: int = 44100) -> None:
    clipped = np.clip(samples, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _compute_fps_envelope(samples: np.ndarray, sr: int, fps: int) -> list[float]:
    spf = max(1, int(sr / fps))
    total_frames = max(1, int(math.ceil(len(samples) / spf)))
    env = []
    for f in range(total_frames):
        seg = samples[f * spf : (f + 1) * spf]
        if len(seg) == 0:
            env.append(0.0)
        else:
            rms = float(np.sqrt(np.mean(seg * seg)))
            val = min(1.0, round(rms * 4.8, 3))
            env.append(val if val > 0.05 else 0.0)
    return env


async def _generate_all_scene_voices() -> dict:
    script_path = WORK_DIR / "01b_final_script.json"
    if not script_path.exists():
        raise FileNotFoundError("01b_final_script.json missing! Run 01b_script_doctor.py first.")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    timeline_path = WORK_DIR / "03_audio_timeline.json"

    existing_map = {}
    if timeline_path.exists():
        try:
            old_data = json.loads(timeline_path.read_text(encoding="utf-8"))
            if old_data.get("engine_version") == "v4_dynamic_cuts":
                for item in old_data.get("scenes", []):
                    wav_file = AUDIO_DIR / item.get("voice_wav", "")
                    if wav_file.exists() and wav_file.stat().st_size > 2000:
                        existing_map[int(item["scene_id"])] = item
        except Exception:
            pass

    sr = 44100
    fps = VIDEO_CONFIG["fps"]
    scene_timelines = []
    temp_dir = AUDIO_DIR / "_tmp_lines"
    temp_dir.mkdir(parents=True, exist_ok=True)

    print(
        f"[03_VoiceStudio] Recording V4 Emotional Cast (Host: {MAIN_NARRATOR_GENDER} + Live Characters, "
        f"sub-second shot sync @ {fps} FPS) for {len(script['scenes'])} scenes..."
    )

    for sc in script["scenes"]:
        sid = int(sc["scene_id"])
        scene_wav_name = f"scene_{sid:02d}_voice.wav"
        scene_wav_path = AUDIO_DIR / scene_wav_name

        if sid in existing_map and scene_wav_path.exists():
            print(f"[03_VoiceStudio] Scene {sid:02d} already cached -> skipping.")
            scene_timelines.append(existing_map[sid])
            continue

        print(f"[03_VoiceStudio] Recording Scene {sid:02d} ({len(sc['dialogues'])} emotional lines)...")

        lead_in = 0.24 if sid > 1 else 0.30
        chunks = [np.zeros(int(lead_in * sr), dtype=np.float32)]
        cursor_sec = lead_in
        dialogue_events = []
        shot_timeline = []

        for d_idx, dlg in enumerate(sc["dialogues"], start=1):
            text = dlg["text"].strip()
            if not text:
                continue

            vp = dlg.get("voice_profile", "NARRATOR_MAIN")
            preset = CAST_PRESETS.get(vp, CAST_PRESETS["NARRATOR_MAIN"])
            emotion = dlg.get("emotion", "chilling_suspense")
            shift = EMOTION_SHIFTS.get(emotion, EMOTION_SHIFTS["chilling_suspense"])

            if shift["pre_silence"] > 0.0:
                chunks.append(np.zeros(int(shift["pre_silence"] * sr), dtype=np.float32))
                cursor_sec += shift["pre_silence"]

            rate = _shift_param(preset["rate"], shift["rate_delta"], "%", -22, 22)
            pitch = _shift_param(preset["pitch"], shift["pitch_delta"], "Hz", -18, 14)

            raw_mp3 = temp_dir / f"s{sid:02d}_d{d_idx:02d}_raw.mp3"
            proc_wav = temp_dir / f"s{sid:02d}_d{d_idx:02d}_fx.wav"

            await _synthesize_edge_tts(
                text=text,
                voice=preset["voice"],
                rate=rate,
                pitch=pitch,
                out_mp3=raw_mp3,
            )
            _apply_clean_cinema_eq(raw_mp3, proc_wav, preset["fx"], emotion)

            line_samples, line_sr = _read_wav_pcm(proc_wav)

            if shift["gasp"] and not vp.startswith("GHOST_"):
                gasp = _synth_sharp_breath(
                    sr=line_sr,
                    seed=sid * 100 + d_idx,
                    heavy=(emotion in ("panting_panic", "shocked_shout")),
                )
                line_samples = np.concatenate([gasp, line_samples])

            line_dur = len(line_samples) / float(line_sr)
            start_sec = round(cursor_sec, 3)
            end_sec = round(cursor_sec + line_dur, 3)

            pause_ms = int(dlg.get("pause_after_ms", 220))
            if dlg.get("sfx_sound"):
                pause_ms = max(pause_ms, 340)
            pause_ms = max(140, min(520, pause_ms))
            block_end_sec = round(end_sec + pause_ms / 1000.0, 3)

            shots_raw = dlg.get("shots") or [{"beat": dlg.get("visual_beat", "old_hall_interior"), "share": 1.0}]
            expanded_shots = _expand_line_shots(
                shots_raw,
                start_sec=start_sec,
                end_sec=block_end_sec,
                hold_torch=bool(dlg.get("hold_torch", False)),
            )
            shot_timeline.extend(expanded_shots)

            dialogue_events.append(
                {
                    "speaker_name": dlg.get("speaker_name", "Narrator"),
                    "voice_profile": vp,
                    "emotion": emotion,
                    "visual_beat": expanded_shots[0]["beat"],
                    "hold_torch": bool(dlg.get("hold_torch", False)),
                    "sfx_sound": dlg.get("sfx_sound", ""),
                    "sfx_pop_word": dlg.get("sfx_pop_word", ""),
                    "text": text,
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                }
            )

            chunks.append(line_samples)
            chunks.append(np.zeros(int((pause_ms / 1000.0) * sr), dtype=np.float32))
            cursor_sec = block_end_sec

            raw_mp3.unlink(missing_ok=True)
            proc_wav.unlink(missing_ok=True)
            # Polite delay between TTS calls prevents Microsoft 1006 IP throttling
            await asyncio.sleep(0.45)

        chunks.append(np.zeros(int(0.30 * sr), dtype=np.float32))
        cursor_sec += 0.30

        full_scene_audio = np.concatenate(chunks)
        _write_wav_pcm(scene_wav_path, full_scene_audio, sr=sr)

        duration_sec = round(len(full_scene_audio) / float(sr), 3)
        lip_envelope = _compute_fps_envelope(full_scene_audio, sr=sr, fps=fps)

        scene_entry = {
            "scene_id": sid,
            "voice_wav": scene_wav_name,
            "duration_sec": duration_sec,
            "total_frames": int(math.ceil(duration_sec * fps)),
            "dialogues": dialogue_events,
            "shot_timeline": shot_timeline,
            "lip_sync_envelope": lip_envelope,
        }
        scene_timelines.append(scene_entry)
        _save_timeline_snapshot(timeline_path, scene_timelines)
        await asyncio.sleep(0.50)

    total_duration = sum(s["duration_sec"] for s in scene_timelines)
    print(
        f"[03_VoiceStudio] V4 VOICES & SUB-SECOND TIMELINE COMPLETE -> {len(scene_timelines)} scenes, "
        f"Total Duration: {round(total_duration / 60.0, 2)} min"
    )
    return _save_timeline_snapshot(timeline_path, scene_timelines)


def _save_timeline_snapshot(path: Path, scene_timelines: list) -> dict:
    total_dur = round(sum(s["duration_sec"] for s in scene_timelines), 3)
    data = {
        "engine_version": "v4_dynamic_cuts",
        "fps": VIDEO_CONFIG["fps"],
        "total_duration_sec": total_dur,
        "total_minutes": round(total_dur / 60.0, 2),
        "scenes": scene_timelines,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def build_voice_tracks() -> dict:
    return asyncio.run(_generate_all_scene_voices())


if __name__ == "__main__":
    build_voice_tracks()
