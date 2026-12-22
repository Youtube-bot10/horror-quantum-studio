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
    VOICE_CAST_PROFILES,
)

# Emotion modifiers stacked on top of each character's base voice profile
EMOTION_TUNING = {
    "calm":        {"rate_delta": -2,  "pitch_delta": 0},
    "mysterious":  {"rate_delta": -6,  "pitch_delta": -2},
    "tense":       {"rate_delta": +2,  "pitch_delta": +1},
    "scared":      {"rate_delta": +7,  "pitch_delta": +4},
    "urgent":      {"rate_delta": +10, "pitch_delta": +3},
    "whisper":     {"rate_delta": -10, "pitch_delta": -4},
    "eerie_ghost": {"rate_delta": -12, "pitch_delta": -5},
}


def _parse_signed_int(val: str) -> int:
    try:
        cleaned = val.replace("%", "").replace("Hz", "").strip()
        return int(cleaned)
    except Exception:
        return 0


def _combine_rate(base_rate: str, emotion: str) -> str:
    base = _parse_signed_int(base_rate)
    delta = EMOTION_TUNING.get(emotion, {}).get("rate_delta", 0)
    total = max(-35, min(25, base + delta))
    return f"{total:+d}%"


def _combine_pitch(base_pitch: str, emotion: str) -> str:
    base = _parse_signed_int(base_pitch)
    delta = EMOTION_TUNING.get(emotion, {}).get("pitch_delta", 0)
    total = max(-25, min(18, base + delta))
    return f"{total:+d}Hz"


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


def _apply_human_and_ghost_fx(raw_mp3: Path, processed_wav: Path, fx_preset: str, emotion: str) -> None:
    """
    Upgrades raw free TTS into cinematic, human-like or haunting multi-layered voice
    using FFmpeg studio EQ, dynamic compression, room acoustics, and reverse ghost echo.
    Output is standardized 44.1kHz mono 16-bit PCM WAV.
    """
    whisper_eq = ",highpass=f=300,lowpass=f=3400,volume=0.88" if emotion == "whisper" else ""

    if fx_preset == "chudail_layered_echo":
        # Dual-layer horror trick: Layer 1 eerie cavernous female voice + Layer 2 reverse-reverb whisper pre-echo
        fc = (
            "[0:a]aresample=44100,aformat=channel_layouts=mono,asplit=2[dry][revsrc];"
            "[dry]highpass=f=180,equalizer=f=2800:t=q:w=1.4:g=3.5,"
            "aecho=0.8:0.86:70|165:0.35|0.22[main];"
            "[revsrc]highpass=f=450,lowpass=f=3600,areverse,"
            "aecho=0.8:0.85:90|180:0.42|0.25,areverse,volume=0.38[preghost];"
            "[main][preghost]amix=inputs=2:duration=longest:dropout_transition=0,"
            "acompressor=threshold=-16dB:ratio=3:attack=10:release=160,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mp3),
            "-filter_complex", fc,
            "-map", "[out]",
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
            str(processed_wav),
        ]
    elif fx_preset == "spirit_deep_cavern":
        # Dual-layer deep male spirit with sub-octave shadow layer & reverse echo
        fc = (
            "[0:a]aresample=44100,aformat=channel_layouts=mono,asplit=2[a1][a2];"
            "[a1]equalizer=f=130:t=q:w=1.1:g=5.0,aecho=0.8:0.88:95|210:0.40|0.25[main];"
            "[a2]asetrate=44100*0.84,aresample=44100,atempo=1.19,lowpass=f=1800,"
            "areverse,aecho=0.8:0.85:110:0.40,areverse,volume=0.45[sub];"
            "[main][sub]amix=inputs=2:duration=longest:dropout_transition=0,"
            "acompressor=threshold=-16dB:ratio=3.5,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mp3),
            "-filter_complex", fc,
            "-map", "[out]",
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
            str(processed_wav),
        ]
    else:
        if fx_preset == "warm_storyteller":
            af = (
                "aresample=44100,aformat=channel_layouts=mono,"
                "highpass=f=75,equalizer=f=220:t=q:w=1.2:g=2.6,"
                "equalizer=f=3200:t=q:w=1.5:g=1.8,"
                "acompressor=threshold=-18dB:ratio=2.4:attack=15:release=180,"
                "aecho=0.8:0.88:26:0.10" + whisper_eq + ",loudnorm=I=-16:TP=-1.5:LRA=11"
            )
        elif fx_preset == "deep_local_voice":
            af = (
                "aresample=44100,aformat=channel_layouts=mono,"
                "asetrate=44100*0.95,aresample=44100,atempo=1.05,"
                "highpass=f=80,equalizer=f=165:t=q:w=1.2:g=3.2,"
                "acompressor=threshold=-16dB:ratio=2.8:attack=12:release=150,"
                "aecho=0.8:0.85:42:0.15" + whisper_eq + ",loudnorm=I=-16:TP=-1.5:LRA=11"
            )
        elif fx_preset == "elder_gravel_reverb":
            af = (
                "aresample=44100,aformat=channel_layouts=mono,"
                "asetrate=44100*0.90,aresample=44100,atempo=1.10,"
                "highpass=f=85,lowpass=f=4400,equalizer=f=145:t=q:w=1.2:g=3.8,"
                "acompressor=threshold=-16dB:ratio=3.0:attack=12:release=160,"
                "aecho=0.8:0.86:62:0.22" + whisper_eq + ",loudnorm=I=-16:TP=-1.5:LRA=11"
            )
        else:  # natural_human_room
            af = (
                "aresample=44100,aformat=channel_layouts=mono,"
                "highpass=f=85,equalizer=f=250:t=q:w=1.2:g=1.8,"
                "equalizer=f=2900:t=q:w=1.4:g=1.2,"
                "acompressor=threshold=-17dB:ratio=2.6:attack=12:release=160,"
                "aecho=0.8:0.85:38:0.14" + whisper_eq + ",loudnorm=I=-16:TP=-1.5:LRA=11"
            )

        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mp3),
            "-af", af,
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
            str(processed_wav),
        ]

    subprocess.run(cmd, check=True)


def _read_wav_pcm(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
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
    """Computes normalized 0.0-1.0 voice amplitude per video frame for realistic Lip-Sync."""
    spf = max(1, int(sr / fps))
    total_frames = max(1, int(math.ceil(len(samples) / spf)))
    env = []
    for f in range(total_frames):
        seg = samples[f * spf : (f + 1) * spf]
        if len(seg) == 0:
            env.append(0.0)
        else:
            rms = float(np.sqrt(np.mean(seg * seg)))
            # Boost natural conversational amplitude into smooth 0..1 mouth openness
            val = min(1.0, round(rms * 4.8, 3))
            env.append(val if val > 0.05 else 0.0)
    return env


async def _generate_all_scene_voices() -> dict:
    script_path = WORK_DIR / "01b_final_script.json"
    if not script_path.exists():
        raise FileNotFoundError("01b_final_script.json missing! Run 01b_script_doctor.py first.")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    timeline_path = WORK_DIR / "03_audio_timeline.json"

    # Resume support: load already synthesized scenes if present
    existing_map = {}
    if timeline_path.exists():
        try:
            old_data = json.loads(timeline_path.read_text(encoding="utf-8"))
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

    print(f"[03_VoiceStudio] Synthesizing multi-character voices for {len(script['scenes'])} scenes...")

    for sc in script["scenes"]:
        sid = int(sc["scene_id"])
        scene_wav_name = f"scene_{sid:02d}_voice.wav"
        scene_wav_path = AUDIO_DIR / scene_wav_name

        if sid in existing_map and scene_wav_path.exists():
            print(f"[03_VoiceStudio] Scene {sid:02d} already cached -> skipping.")
            scene_timelines.append(existing_map[sid])
            continue

        print(f"[03_VoiceStudio] Recording Scene {sid:02d} ({len(sc['dialogues'])} dialogue lines)...")

        # Atmospheric breathing lead-in (0.65s) before first line
        lead_in_samples = np.zeros(int(0.65 * sr), dtype=np.float32)
        chunks = [lead_in_samples]
        cursor_sec = 0.65
        dialogue_events = []

        for d_idx, dlg in enumerate(sc["dialogues"], start=1):
            text = dlg["text"].strip()
            if not text:
                continue

            vp = dlg.get("voice_profile", "NARRATOR_FEMALE")
            profile = VOICE_CAST_PROFILES.get(vp, VOICE_CAST_PROFILES["NARRATOR_FEMALE"])
            emotion = dlg.get("emotion", "tense")

            rate = _combine_rate(profile["rate"], emotion)
            pitch = _combine_pitch(profile["pitch"], emotion)

            raw_mp3 = temp_dir / f"s{sid:02d}_d{d_idx:02d}_raw.mp3"
            proc_wav = temp_dir / f"s{sid:02d}_d{d_idx:02d}_fx.wav"

            await _synthesize_edge_tts(
                text=text,
                voice=profile["edge_voice"],
                rate=rate,
                pitch=pitch,
                out_mp3=raw_mp3,
            )
            _apply_human_and_ghost_fx(raw_mp3, proc_wav, profile["audio_fx"], emotion)

            line_samples, line_sr = _read_wav_pcm(proc_wav)
            line_dur = len(line_samples) / float(line_sr)

            start_sec = round(cursor_sec, 3)
            end_sec = round(cursor_sec + line_dur, 3)

            dialogue_events.append(
                {
                    "speaker_name": dlg.get("speaker_name", "Storyteller"),
                    "voice_profile": vp,
                    "emotion": emotion,
                    "text": text,
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                }
            )

            chunks.append(line_samples)
            cursor_sec += line_dur

            # Natural cinematic pause between dialogues
            pause_ms = max(250, min(1400, int(dlg.get("pause_after_ms", 450))))
            pause_samples = np.zeros(int((pause_ms / 1000.0) * sr), dtype=np.float32)
            chunks.append(pause_samples)
            cursor_sec += pause_ms / 1000.0

            # Clean temporary line files to keep disk tiny
            raw_mp3.unlink(missing_ok=True)
            proc_wav.unlink(missing_ok=True)

        # Atmospheric outro tail (0.85s) so scene transitions feel cinematic
        tail_samples = np.zeros(int(0.85 * sr), dtype=np.float32)
        chunks.append(tail_samples)
        cursor_sec += 0.85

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

        # Save incremental progress after every scene
        _save_timeline_snapshot(timeline_path, scene_timelines)
        time.sleep(0.5)

    total_duration = sum(s["duration_sec"] for s in scene_timelines)
    print(
        f"[03_VoiceStudio] ALL VOICES COMPLETE -> {len(scene_timelines)} scenes, "
        f"Total Duration: {round(total_duration / 60.0, 2)} minutes!"
    )
    return _save_timeline_snapshot(timeline_path, scene_timelines)


def _save_timeline_snapshot(path: Path, scene_timelines: list) -> dict:
    total_dur = round(sum(s["duration_sec"] for s in scene_timelines), 3)
    data = {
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
