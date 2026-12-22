import json
import subprocess
import wave
from pathlib import Path
import numpy as np

from agents.config import (
    WORK_DIR,
    AUDIO_DIR,
    SCENES_DIR,
    OUTPUT_DIR,
)

SR = 44100


# ==============================================================================
# 1. PURE-NUMPY DSP UTILITIES (100% COPYRIGHT-FREE PROCEDURAL AUDIO ENGINE)
# ==============================================================================
def _smooth_filter(sig: np.ndarray, window: int) -> np.ndarray:
    """Fast pure-NumPy low-pass / smoothing filter (no scipy required)."""
    if window <= 1 or len(sig) < window:
        return sig
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(sig, kernel, mode="same").astype(np.float32)


def _bandpass_approx(sig: np.ndarray, low_win: int, high_win: int) -> np.ndarray:
    low_passed = _smooth_filter(sig, low_win)
    very_low = _smooth_filter(sig, high_win)
    return (low_passed - very_low).astype(np.float32)


def _read_mono_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if wf.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
        return data


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray, sr: int = SR) -> None:
    n = min(len(left), len(right))
    stereo = np.stack([left[:n], right[:n]], axis=1)
    # Soft analog-style saturation limiter to prevent any harsh clipping
    stereo = np.tanh(stereo * 1.15) * 0.94
    pcm = (np.clip(stereo, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ==============================================================================
# 2. PROCEDURAL SCENE-SPECIFIC HORROR BGM COMPOSER
# ==============================================================================
def synthesize_horror_bgm(duration_sec: float, mood: str, scene_id: int) -> tuple[np.ndarray, np.ndarray]:
    """Generates unique, non-repetitive, copyright-free stereo horror BGM per scene."""
    n = max(1, int(duration_sec * SR))
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(scene_id * 4099 + 77)

    # Shift musical root note slightly every scene so no two scenes sound monotonous
    root_table = [46.25, 49.00, 51.91, 55.00, 58.27, 61.74]  # F#1 to B1 dark sub-roots
    root = root_table[scene_id % len(root_table)]

    if mood == "tense_strings":
        # Dissonant minor-second + tritone cinematic horror strings swell
        lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.14 * t + scene_id)
        s1 = np.sin(2 * np.pi * root * 2.0 * t)
        s2 = np.sin(2 * np.pi * (root * 2.0 * 1.059) * t + 0.4) * 0.75  # eerie minor 2nd
        s3 = np.sin(2 * np.pi * (root * 2.0 * 1.414) * t) * 0.50        # devil's tritone
        s4 = np.sin(2 * np.pi * (root * 4.006) * t) * 0.25
        base_l = (s1 + s2 + s3 + s4) * lfo * 0.16
        base_r = (s1 + s2 * 0.85 + np.sin(2 * np.pi * (root * 2.0 * 1.418) * t) * 0.55) * lfo * 0.16

    elif mood == "chase_pulse":
        # Driving sub-bass thriller pulse (118 BPM tension)
        beat = np.maximum(0.0, np.sin(2 * np.pi * 1.95 * t)) ** 3
        sub = np.sin(2 * np.pi * root * t) * (0.4 + 0.6 * beat)
        mid = np.sin(2 * np.pi * (root * 3.0) * t) * beat * 0.35
        grit = _bandpass_approx(rng.standard_normal(n).astype(np.float32), 16, 120) * beat * 0.14
        base_l = (sub + mid + grit) * 0.22
        base_r = (sub + mid * 0.9 - grit) * 0.22

    elif mood == "tragic_haunting":
        # Lonely haunting piano/bell-like minor arpeggio over soft wind pad
        notes = [root * 4.0, root * 4.757, root * 6.0, root * 5.339]  # Minor 6th haunting motif
        melody = np.zeros(n, dtype=np.float32)
        step_sec = 2.6
        idx = 0
        cursor = 0.0
        while cursor < duration_sec:
            freq = notes[idx % len(notes)]
            start_i = int(cursor * SR)
            note_len = min(int(3.2 * SR), n - start_i)
            if note_len > 100:
                nt = np.linspace(0.0, note_len / SR, note_len, dtype=np.float32)
                env = np.exp(-1.25 * nt) * (1.0 - np.exp(-35.0 * nt))
                tone = (np.sin(2 * np.pi * freq * nt) + 0.35 * np.sin(2 * np.pi * freq * 2.0 * nt)) * env
                melody[start_i : start_i + note_len] += tone * 0.18
            cursor += step_sec
            idx += 1
        pad = np.sin(2 * np.pi * root * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.08 * t)) * 0.12
        base_l = pad + melody
        base_r = pad + np.roll(melody, int(0.035 * SR)) * 0.92

    elif mood == "deep_silence_build":
        # Almost-silent sub-rumble that slowly climbs in dread
        climb = np.linspace(0.25, 1.0, n, dtype=np.float32)
        sub = np.sin(2 * np.pi * (root * 0.85) * t) * climb * 0.14
        air = _smooth_filter(rng.standard_normal(n).astype(np.float32), 90) * climb * 0.08
        base_l = sub + air
        base_r = sub - air * 0.8

    elif mood == "climax_dread":
        # Heavy cinematic brassy sub-drone + rising dissonant choir shimmer
        swell = 0.55 + 0.45 * np.sin(2 * np.pi * 0.22 * t)
        drone = np.tanh((np.sin(2 * np.pi * root * t) + 0.6 * np.sin(2 * np.pi * root * 1.5 * t)) * 1.8) * 0.18
        shimmer = np.sin(2 * np.pi * (root * 6.0 + 18.0 * (t / max(1.0, duration_sec))) * t) * swell * 0.10
        base_l = drone + shimmer
        base_r = drone + np.sin(2 * np.pi * (root * 6.05 + 18.0 * (t / max(1.0, duration_sec))) * t) * swell * 0.10

    else:  # eerie_drone (default)
        lfo_l = 0.55 + 0.45 * np.sin(2 * np.pi * 0.09 * t)
        lfo_r = 0.55 + 0.45 * np.sin(2 * np.pi * 0.11 * t + 1.2)
        d1 = np.sin(2 * np.pi * root * t) * 0.18
        d2 = np.sin(2 * np.pi * (root * 1.498) * t) * 0.10
        d3 = np.sin(2 * np.pi * (root * 2.828) * t) * 0.06  # eerie overtone
        base_l = (d1 + d2 + d3) * lfo_l
        base_r = (d1 + d2 * 0.9 + d3 * 1.1) * lfo_r

    # Smooth fade-in and fade-out on scene edges
    fade_n = min(int(1.2 * SR), n // 4)
    if fade_n > 10:
        fin = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        fout = np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
        base_l[:fade_n] *= fin
        base_r[:fade_n] *= fin
        base_l[-fade_n:] *= fout
        base_r[-fade_n:] *= fout

    return base_l.astype(np.float32), base_r.astype(np.float32)


# ==============================================================================
# 3. PROCEDURAL HORROR SFX GENERATOR (13 ATMOSPHERIC & PSYCHOLOGICAL CUES)
# ==============================================================================
def synthesize_sfx_layer(
    duration_sec: float, sfx_cues: list[str], scare_peak_pct: float, scene_id: int
) -> tuple[np.ndarray, np.ndarray]:
    n = max(1, int(duration_sec * SR))
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(scene_id * 7919 + 313)

    sfx_l = np.zeros(n, dtype=np.float32)
    sfx_r = np.zeros(n, dtype=np.float32)

    for cue in sfx_cues:
        if cue == "wind_howl":
            noise = rng.standard_normal(n).astype(np.float32)
            wind = _bandpass_approx(noise, 18, 140)
            gust = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.13 * t + scene_id)) ** 2
            howl = np.sin(2 * np.pi * (240 + 55 * np.sin(2 * np.pi * 0.16 * t)) * t) * gust * 0.035
            sfx_l += (wind * gust * 0.22) + howl
            sfx_r += np.roll(wind * gust * 0.22, int(0.025 * SR)) + howl * 0.85

        elif cue == "night_crickets":
            chirp_gate = (np.sin(2 * np.pi * 1.4 * t) > 0.35).astype(np.float32)
            pulse = (0.5 + 0.5 * np.sin(2 * np.pi * 24.0 * t)) * chirp_gate
            tone = np.sin(2 * np.pi * 4350.0 * t) * pulse * 0.028
            sfx_l += tone * 0.8
            sfx_r += np.roll(tone, int(0.18 * SR)) * 1.0

        elif cue == "rain_storm":
            noise = rng.standard_normal(n).astype(np.float32)
            rain = _bandpass_approx(noise, 4, 32) * 0.18
            sfx_l += rain
            sfx_r += _bandpass_approx(rng.standard_normal(n).astype(np.float32), 4, 32) * 0.18

        elif cue == "thunder_distant":
            for pos in [0.22, 0.68]:
                s_i = int(duration_sec * pos * SR)
                t_len = min(int(4.0 * SR), n - s_i)
                if t_len > 200:
                    nt = np.linspace(0.0, t_len / SR, t_len, dtype=np.float32)
                    rumble = _smooth_filter(rng.standard_normal(t_len).astype(np.float32), 95)
                    env = np.exp(-0.85 * nt) * (1.0 - np.exp(-14.0 * nt))
                    th = rumble * env * 0.95
                    sfx_l[s_i : s_i + t_len] += th
                    sfx_r[s_i : s_i + t_len] += np.roll(th, int(0.04 * SR))

        elif cue in ("heartbeat_slow", "heartbeat_fast"):
            bpm = 64.0 if cue == "heartbeat_slow" else 112.0
            period = 60.0 / bpm
            cur = 0.5
            while cur < duration_sec - 0.5:
                for offset, amp in [(0.0, 0.34), (0.22, 0.22)]:
                    s_i = int((cur + offset) * SR)
                    b_len = min(int(0.18 * SR), n - s_i)
                    if b_len > 20:
                        bt = np.linspace(0.0, b_len / SR, b_len, dtype=np.float32)
                        thump = np.sin(2 * np.pi * (62.0 - 25.0 * bt) * bt) * np.exp(-20.0 * bt) * amp
                        sfx_l[s_i : s_i + b_len] += thump
                        sfx_r[s_i : s_i + b_len] += thump
                cur += period

        elif cue == "footsteps_gravel":
            step_interval = 0.72
            cur = 1.0
            side = 0
            while cur < duration_sec - 1.0:
                s_i = int(cur * SR)
                f_len = min(int(0.14 * SR), n - s_i)
                if f_len > 20:
                    ft = np.linspace(0.0, f_len / SR, f_len, dtype=np.float32)
                    crunch = _bandpass_approx(rng.standard_normal(f_len).astype(np.float32), 6, 45)
                    env = np.exp(-26.0 * ft) * 0.22
                    if side % 2 == 0:
                        sfx_l[s_i : s_i + f_len] += crunch * env
                        sfx_r[s_i : s_i + f_len] += crunch * env * 0.65
                    else:
                        sfx_l[s_i : s_i + f_len] += crunch * env * 0.65
                        sfx_r[s_i : s_i + f_len] += crunch * env
                cur += step_interval
                side += 1

        elif cue == "creaking_door":
            s_i = int(duration_sec * 0.38 * SR)
            c_len = min(int(1.6 * SR), n - s_i)
            if c_len > 100:
                ct = np.linspace(0.0, c_len / SR, c_len, dtype=np.float32)
                freq = 310.0 + 140.0 * np.sin(2 * np.pi * 0.8 * ct) + 35.0 * np.sin(2 * np.pi * 17.0 * ct)
                creak = np.tanh(np.sin(2 * np.pi * np.cumsum(freq) / SR) * 2.2) * np.sin(np.pi * ct / (c_len / SR)) * 0.11
                sfx_l[s_i : s_i + c_len] += creak * 0.6
                sfx_r[s_i : s_i + c_len] += creak

        elif cue == "eerie_anklets":
            # Haunting distant Indian payal / ghungroo metallic chime steps
            cur = 2.2
            while cur < duration_sec - 1.5:
                s_i = int(cur * SR)
                a_len = min(int(0.35 * SR), n - s_i)
                if a_len > 50:
                    at = np.linspace(0.0, a_len / SR, a_len, dtype=np.float32)
                    bell = (
                        np.sin(2 * np.pi * 5240.0 * at)
                        + 0.7 * np.sin(2 * np.pi * 6890.0 * at)
                        + 0.5 * np.sin(2 * np.pi * 8120.0 * at)
                    ) * np.exp(-9.5 * at) * 0.055
                    sfx_l[s_i : s_i + a_len] += bell * 0.45
                    sfx_r[s_i : s_i + a_len] += bell
                cur += 2.35

        elif cue == "clock_ticking":
            cur = 0.5
            tick = True
            while cur < duration_sec - 0.5:
                s_i = int(cur * SR)
                k_len = min(int(0.045 * SR), n - s_i)
                if k_len > 10:
                    kt = np.linspace(0.0, k_len / SR, k_len, dtype=np.float32)
                    freq = 1650.0 if tick else 1280.0
                    click = np.sin(2 * np.pi * freq * kt) * np.exp(-90.0 * kt) * 0.14
                    sfx_l[s_i : s_i + k_len] += click
                    sfx_r[s_i : s_i + k_len] += click * 0.85
                tick = not tick
                cur += 1.0

        elif cue == "whisper_ghost":
            s_i = int(duration_sec * 0.52 * SR)
            w_len = min(int(2.4 * SR), n - s_i)
            if w_len > 100:
                wt = np.linspace(0.0, w_len / SR, w_len, dtype=np.float32)
                w_noise = _bandpass_approx(rng.standard_normal(w_len).astype(np.float32), 7, 38)
                w_env = np.sin(np.pi * wt / (w_len / SR)) * (0.5 + 0.5 * np.sin(2 * np.pi * 6.5 * wt))
                sfx_l[s_i : s_i + w_len] += w_noise * w_env * 0.18
                sfx_r[s_i : s_i + w_len] += np.roll(w_noise * w_env * 0.18, int(0.05 * SR))

        elif cue == "scare_sting_riser":
            peak_pos = scare_peak_pct if 0.15 <= scare_peak_pct <= 0.90 else 0.72
            peak_i = int(duration_sec * peak_pos * SR)
            rise_len = min(int(2.2 * SR), peak_i)
            if rise_len > 200:
                rt = np.linspace(0.0, 1.0, rise_len, dtype=np.float32)
                freq = 140.0 + 980.0 * (rt ** 2)
                riser = np.sin(2 * np.pi * np.cumsum(freq) / SR) * (rt ** 1.6) * 0.24
                sfx_l[peak_i - rise_len : peak_i] += riser
                sfx_r[peak_i - rise_len : peak_i] += riser
            # Sharp horror impact boom right at peak
            hit_len = min(int(1.6 * SR), n - peak_i)
            if hit_len > 100:
                ht = np.linspace(0.0, hit_len / SR, hit_len, dtype=np.float32)
                boom = (
                    np.sin(2 * np.pi * (85.0 - 45.0 * np.minimum(ht, 1.0)) * ht) * 0.45
                    + np.sin(2 * np.pi * 740.0 * ht) * 0.18
                    + np.sin(2 * np.pi * 785.0 * ht) * 0.16
                ) * np.exp(-2.8 * ht)
                sfx_l[peak_i : peak_i + hit_len] += boom
                sfx_r[peak_i : peak_i + hit_len] += boom

    return sfx_l, sfx_r


# ==============================================================================
# 4. PSYCHOLOGICAL AUDIO MIXING (AUTO-DUCKING + DEAD SILENCE DROP)
# ==============================================================================
def mix_scene_audio(voice_wav: Path, out_mix_wav: Path, d_meta: dict) -> None:
    voice = _read_mono_wav(voice_wav)
    n = len(voice)
    actual_dur = n / float(SR)

    bgm_l, bgm_r = synthesize_horror_bgm(actual_dur, d_meta.get("bgm_mood", "eerie_drone"), d_meta["scene_id"])
    sfx_l, sfx_r = synthesize_sfx_layer(
        actual_dur,
        d_meta.get("sfx_cues", ["wind_howl"]),
        float(d_meta.get("scare_peak_at_percent", 0.0)),
        d_meta["scene_id"],
    )

    # Trim/pad to exact voice length
    bgm_l, bgm_r = bgm_l[:n], bgm_r[:n]
    sfx_l, sfx_r = sfx_l[:n], sfx_r[:n]

    # Convert directed BGM volume dB into linear gain
    bgm_db = float(d_meta.get("bgm_volume_db", -16.0))
    bgm_gain = 10.0 ** (max(-26.0, min(-9.0, bgm_db)) / 20.0)

    # Smart Voice-Activity Auto-Ducking: ducks BGM smoothly when anyone speaks
    speech_env = _smooth_filter(np.abs(voice), int(0.35 * SR))
    speech_mask = np.clip(speech_env * 14.0, 0.0, 1.0)
    duck_curve = (1.0 - 0.58 * speech_mask) * bgm_gain

    # Psychological Dead-Silence Drop right before scare peak (creates real chills!)
    if "dead_silence_drop" in d_meta.get("sfx_cues", []):
        peak = float(d_meta.get("scare_peak_at_percent", 0.72))
        if peak < 0.2 or peak > 0.92:
            peak = 0.72
        drop_end = int(n * peak)
        drop_start = max(0, drop_end - int(1.8 * SR))
        duck_curve[drop_start:drop_end] *= 0.08
        sfx_l[drop_start:drop_end] *= 0.12
        sfx_r[drop_start:drop_end] *= 0.12

    mix_l = voice * 0.94 + bgm_l * duck_curve + sfx_l * 0.78
    mix_r = voice * 0.94 + bgm_r * duck_curve + sfx_r * 0.78

    _write_stereo_wav(out_mix_wav, mix_l, mix_r, sr=SR)


# ==============================================================================
# 5. CLEAN CINEMA MASTER ASSEMBLY (NO CAPTIONS — FULL SCREEN + LOSSLESS PASS)
# ==============================================================================
def assemble_master_video() -> Path:
    direction = json.loads((WORK_DIR / "02_direction_plan.json").read_text(encoding="utf-8"))
    timeline = json.loads((WORK_DIR / "03_audio_timeline.json").read_text(encoding="utf-8"))

    mc = direction["master_config"]
    edit_style = mc.get("EDITING_STYLE", {})
    edit_code = edit_style.get("code", "EDIT-CINEMA-SLOWBURN")
    dir_map = {int(d["scene_id"]): d for d in direction["scene_directions"]}

    # Vary transition fade durations per editing style so videos never feel repetitive
    fade_map = {
        "EDIT-CINEMA-SLOWBURN": (0.55, 0.60),
        "EDIT-PSYCH-PULSE":     (0.25, 0.30),
        "EDIT-NOIR-GRAPHIC":    (0.18, 0.22),
        "EDIT-DOCU-TRUECASE":   (0.40, 0.45),
    }
    fade_in_d, fade_out_d = fade_map.get(edit_code, (0.40, 0.45))

    muxed_dir = WORK_DIR / "muxed_scenes"
    muxed_dir.mkdir(parents=True, exist_ok=True)
    concat_entries = []

    print(
        f"[05_Mixer] Mixing {len(timeline['scenes'])} clean full-screen scenes with procedural BGM/SFX "
        f"(Editing Style: {edit_code}, Captions: OFF)..."
    )

    for sc in timeline["scenes"]:
        sid = int(sc["scene_id"])
        scene_mp4 = SCENES_DIR / f"scene_{sid:02d}.mp4"
        voice_wav = AUDIO_DIR / sc["voice_wav"]
        if not scene_mp4.exists() or not voice_wav.exists():
            raise FileNotFoundError(f"Missing video or voice asset for Scene {sid:02d}!")

        mix_wav = AUDIO_DIR / f"scene_{sid:02d}_mix.wav"
        muxed_mp4 = muxed_dir / f"scene_{sid:02d}_muxed.mp4"
        d_meta = dir_map.get(sid, {"scene_id": sid, "bgm_mood": "eerie_drone", "sfx_cues": ["wind_howl"]})

        # Step A: Mix voice + procedural BGM + SFX + psychological auto-ducking
        mix_scene_audio(voice_wav, mix_wav, d_meta)

        # Step B: Apply clean cinema transitions (zero text clutter on screen)
        dur = float(sc["duration_sec"])
        fade_out_st = max(0.2, round(dur - fade_out_d, 3))
        vf = f"fade=t=in:st=0:d={fade_in_d},fade=t=out:st={fade_out_st}:d={fade_out_d}"

        cmd_mux = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(scene_mp4),
            "-i", str(mix_wav),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-shortest",
            str(muxed_mp4),
        ]
        subprocess.run(cmd_mux, check=True)
        concat_entries.append(f"file '{muxed_mp4.resolve().as_posix()}'")
        print(f"    -> Scene {sid:02d} clean audio-visual mux complete ({round(dur, 1)}s)")

    # Step C: Seamless Concatenation of all scenes
    concat_file = WORK_DIR / "concat_list.txt"
    concat_file.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")

    raw_master = WORK_DIR / "master_joined.mp4"
    print("[05_Mixer] Joining all scenes into seamless long-form cinema film...")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(raw_master),
        ],
        check=True,
    )

    # Step D: Lossless Video Passthrough (-c:v copy) + Cinema Warm Audio Mastering (-14 LUFS)
    final_mp4 = OUTPUT_DIR / "final_horror_master.mp4"
    print("[05_Mixer] Mastering final clean full-screen YouTube MP4 (Lossless Video + -14 LUFS Audio)...")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_master),
            "-c:v", "copy",
            "-af", "highpass=f=32,equalizer=f=95:t=q:w=1.2:g=1.4,loudnorm=I=-14:TP=-1.0:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )

    # Free intermediate disk space on cloud runner
    raw_master.unlink(missing_ok=True)

    size_mb = round(final_mp4.stat().st_size / (1024 * 1024), 2)
    print(f"[05_Mixer] CLEAN MASTER VIDEO READY -> {final_mp4} ({size_mb} MB)")
    return final_mp4


if __name__ == "__main__":
    assemble_master_video()
