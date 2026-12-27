import asyncio
import json
import math
import subprocess
import wave
import time
from pathlib import Path
import numpy as np
import edge_tts

from agents.config import (
    WORK_DIR,
    AUDIO_DIR,
    VIDEO_CONFIG,
)

# ==============================================================================
# YOUR CHANNEL'S SIGNATURE VOICE IDENTITY
# Set "female" (unique gripping female host + male/female live cast)
# OR  "male"   (warm deep male host + female/male live cast)
# ==============================================================================
MAIN_NARRATOR_GENDER = "female"

def _build_cast_presets() -> dict:
    if MAIN_NARRATOR_GENDER == "male":
        narrator = {"voice": "hi-IN-MadhurNeural", "rate": "+1%", "pitch": "-2Hz", "fx": "studio_host"}
    else:
        narrator = {"voice": "hi-IN-SwaraNeural",  "rate": "-1%", "pitch": "-2Hz", "fx": "studio_host"}

    return {
        "NARRATOR_MAIN":   narrator,
        "NARRATOR_FEMALE": {"voice": "hi-IN-SwaraNeural",  "rate": "-1%",  "pitch": "-2Hz",  "fx": "studio_host"},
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

# Subtle natural acting adjustments (ZERO harsh robotic distortion!)
EMOTION_SHIFTS = {
    "calm_mystery":      {"rate_delta": -2, "pitch_delta": -1},
    "chilling_suspense": {"rate_delta": -4, "pitch_delta": -1},
    "nervous":           {"rate_delta": +3, "pitch_delta": +1},
    "trembling_fear":    {"rate_delta": +4, "pitch_delta": +2},
    "scared":            {"rate_delta": +5, "pitch_delta": +2},
    "breathless_panic":  {"rate_delta": +7, "pitch_delta": +3},
    "shocked_shout":     {"rate_delta": +6, "pitch_delta": +4},
    "whisper":           {"rate_delta": -6, "pitch_delta": -2},
    "eerie_ghost":       {"rate_delta": -8, "pitch_delta": -3},
}


def _shift_param(base: str, delta: int, unit: str, lo: int, hi: int) -> str:
    try:
        val = int(base.replace(unit, "").strip())
    except Exception:
        val = 0
    out = max(lo, min(hi, val + delta))
    return f"{out:+d}{unit}"


async def _synthesize_edge_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    last_err = None
    for attempt in range(4):
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            await communicate.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 400:
                return
        except Exception as e:
            last_err = e
            await asyncio.sleep((attempt + 1) * 3)
    raise RuntimeError(f"Edge-TTS failed after retries: {last_err}")


def _apply_clean_cinema_eq(raw_mp3: Path, processed_wav: Path, fx_mode: str, emotion: str) -> None:
    """
    Studio podcast & cinema dialogue mastering.
    NO robotic tremolo or harsh buzzing — clean, warm, natural human sound!
    """
    trim = (
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB,"
        "areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB,areverse"
    )

    whisper_eq = ",highpass=f=240,lowpass=f=4200,volume=0.90" if emotion == "whisper" else ""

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
            "aecho=0.8:0.88:34:0.10" + whisper_eq + ","
            "acompressor=threshold=-16dB:ratio=2.6:attack=12:release=150,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
    elif fx_mode == "deep_character":
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=70,equalizer=f=145:t=q:w=1.1:g=3.2,equalizer=f=3000:t=q:w=1.4:g=1.8,"
            "aecho=0.8:0.87:28:0.09" + whisper_eq + ","
            "acompressor=threshold=-16dB:ratio=2.5:attack=10:release=140,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
    elif fx_mode == "clean_character":
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=85,equalizer=f=220:t=q:w=1.2:g=1.6,equalizer=f=3200:t=q:w=1.4:g=2.0,"
            "aecho=0.8:0.87:24:0.08" + whisper_eq + ","
            "acompressor=threshold=-16dB:ratio=2.5:attack=10:release=140,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
    else:  # studio_host (Warm, silky, authoritative channel storyteller)
        af = (
            f"aresample=44100,aformat=channel_layouts=mono,{trim},"
            "highpass=f=70,equalizer=f=165:t=q:w=1.1:g=3.0,"
            "equalizer=f=450:t=q:w=1.3:g=-1.2,"
            "equalizer=f=3400:t=q:w=1.4:g=2.2" + whisper_eq + ","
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
            if old_data.get("engine_version") == "v3_original_hybrid":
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
        f"[03_VoiceStudio] Recording Original Hybrid Cast (Host: {MAIN_NARRATOR_GENDER} + Live Characters, "
        f"{fps} FPS sync) for {len(script['scenes'])} scenes..."
    )

    for sc in script["scenes"]:
        sid = int(sc["scene_id"])
        scene_wav_name = f"scene_{sid:02d}_voice.wav"
        scene_wav_path = AUDIO_DIR / scene_wav_name

        if sid in existing_map and scene_wav_path.exists():
            print(f"[03_VoiceStudio] Scene {sid:02d} already cached -> skipping.")
            scene_timelines.append(existing_map[sid])
            continue

        print(f"[03_VoiceStudio] Recording Scene {sid:02d} ({len(sc['dialogues'])} hybrid lines)...")

        lead_in = 0.28 if sid > 1 else 0.35
        chunks = [np.zeros(int(lead_in * sr), dtype=np.float32)]
        cursor_sec = lead_in
        dialogue_events = []

        for d_idx, dlg in enumerate(sc["dialogues"], start=1):
            text = dlg["text"].strip()
            if not text:
                continue

            vp = dlg.get("voice_profile", "NARRATOR_MAIN")
            preset = CAST_PRESETS.get(vp, CAST_PRESETS["NARRATOR_MAIN"])
            emotion = dlg.get("emotion", "chilling_suspense")
            shift = EMOTION_SHIFTS.get(emotion, {"rate_delta": 0, "pitch_delta": 0})

            rate = _shift_param(preset["rate"], shift["rate_delta"], "%", -22, 18)
            pitch = _shift_param(preset["pitch"], shift["pitch_delta"], "Hz", -18, 12)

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
            line_dur = len(line_samples) / float(line_sr)
            start_sec = round(cursor_sec, 3)
            end_sec = round(cursor_sec + line_dur, 3)

            dialogue_events.append(
                {
                    "speaker_name": dlg.get("speaker_name", "Narrator"),
                    "voice_profile": vp,
                    "emotion": emotion,
                    "visual_beat": dlg.get("visual_beat", "old_hall_interior"),
                    "hold_torch": bool(dlg.get("hold_torch", False)),
                    "sfx_sound": dlg.get("sfx_sound", ""),
                    "sfx_pop_word": dlg.get("sfx_pop_word", ""),
                    "text": text,
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                }
            )

            chunks.append(line_samples)
            cursor_sec += line_dur

            pause_ms = int(dlg.get("pause_after_ms", 240))
            if dlg.get("sfx_sound"):
                pause_ms = max(pause_ms, 400)
            pause_ms = max(160, min(580, pause_ms))
            chunks.append(np.zeros(int((pause_ms / 1000.0) * sr), dtype=np.float32))
            cursor_sec += pause_ms / 1000.0

            raw_mp3.unlink(missing_ok=True)
            proc_wav.unlink(missing_ok=True)

        chunks.append(np.zeros(int(0.35 * sr), dtype=np.float32))
        cursor_sec += 0.35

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
            "lip_sync_envelope": lip_envelope,
        }
        scene_timelines.append(scene_entry)
        _save_timeline_snapshot(timeline_path, scene_timelines)
        time.sleep(0.35)

    total_duration = sum(s["duration_sec"] for s in scene_timelines)
    print(
        f"[03_VoiceStudio] HYBRID VOICES COMPLETE -> {len(scene_timelines)} scenes, "
        f"Total Duration: {round(total_duration / 60.0, 2)} min"
    )
    return _save_timeline_snapshot(timeline_path, scene_timelines)


def _save_timeline_snapshot(path: Path, scene_timelines: list) -> dict:
    total_dur = round(sum(s["duration_sec"] for s in scene_timelines), 3)
    data = {
        "engine_version": "v3_original_hybrid",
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
