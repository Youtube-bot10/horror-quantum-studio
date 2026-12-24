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


def _match_length(arr: np.ndarray, n: int) -> np.ndarray:
    """Guarantees exact 1D array length n (prevents 1-sample floating-point broadcast errors)."""
    if len(arr) == n:
        return arr.astype(np.float32, copy=False)
    if len(arr) > n:
        return arr[:n].astype(np.float32, copy=False)
    return np.pad(arr, (0, n - len(arr)), mode="constant").astype(np.float32)


def _smooth_filter(sig: np.ndarray, window: int) -> np.ndarray:
    if window <= 1 or len(sig) < window:
        return sig.astype(np.float32, copy=False)
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(sig, kernel, mode="same").astype(np.float32)


def _bandpass_approx(sig: np.ndarray, low_win: int, high_win: int) -> np.ndarray:
    return (_smooth_filter(sig, low_win) - _smooth_filter(sig, high_win)).astype(np.float32)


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
    stereo = np.tanh(stereo * 1.12) * 0.94
    pcm = (np.clip(stereo, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ==============================================================================
# V2 CONTINUOUS SUBTLE HORROR SUSPENSE BGM COMPOSER (100% COPYRIGHT-FREE)
# ==============================================================================
def synthesize_horror_bgm(
    duration_sec: float, mood: str, scene_id: int, target_samples: int | None = None
) -> tuple[np.ndarray, np.ndarray]:
    n = max(1, int(target_samples) if target_samples is not None else int(round(duration_sec * SR)))
    actual_dur = n / float(SR)
    t = np.linspace(0.0, actual_dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(scene_id * 4099 + 91)

    root_table = [49.00, 51.91, 55.00, 58.27, 61.74, 46.25]
    root = root_table[scene_id % len(root_table)]

    if mood == "eerie_musicbox":
        ratios = [8.0, 9.514, 12.0, 11.314, 8.0, 8.476, 12.0, 9.514]
        bell_l = np.zeros(n, dtype=np.float32)
        bell_r = np.zeros(n, dtype=np.float32)
        cursor = 0.6
        idx = 0
        while cursor < actual_dur - 0.5:
            freq = root * ratios[idx % len(ratios)]
            detune = 1.0 + (0.004 if idx % 3 == 0 else -0.003)
            s_i = int(cursor * SR)
            note_len = min(int(2.4 * SR), n - s_i)
            if note_len > 100:
                nt = np.linspace(0.0, note_len / SR, note_len, dtype=np.float32)
                env = np.exp(-2.1 * nt) * (1.0 - np.exp(-55.0 * nt))
                tone = (
                    np.sin(2 * np.pi * freq * detune * nt)
                    + 0.30 * np.sin(2 * np.pi * freq * 2.0 * nt)
                    + 0.12 * np.sin(2 * np.pi * freq * 3.0 * nt)
                ) * env * 0.14
                if idx % 2 == 0:
                    bell_l[s_i : s_i + note_len] += tone
                    bell_r[s_i : s_i + note_len] += tone * 0.72
                else:
                    bell_l[s_i : s_i + note_len] += tone * 0.72
                    bell_r[s_i : s_i + note_len] += tone
            cursor += 1.45 if (idx % 4 != 3) else 2.25
            idx += 1

        pad_lfo = 0.60 + 0.40 * np.sin(2 * np.pi * 0.10 * t)
        pad = (
            np.sin(2 * np.pi * root * t) * 0.17
            + np.sin(2 * np.pi * (root * 1.498) * t) * 0.09
            + np.sin(2 * np.pi * (root * 2.119) * t) * 0.05
        ) * pad_lfo
        base_l = pad + bell_l
        base_r = pad + np.roll(bell_r, int(0.04 * SR))

    elif mood == "tense_strings":
        lfo = 0.58 + 0.42 * np.sin(2 * np.pi * 0.15 * t + scene_id)
        s1 = np.sin(2 * np.pi * root * 2.0 * t)
        s2 = np.sin(2 * np.pi * (root * 2.0 * 1.059) * t + 0.3) * 0.78
        s3 = np.sin(2 * np.pi * (root * 2.0 * 1.414) * t) * 0.52
        sub = np.sin(2 * np.pi * root * t) * 0.85
        base_l = (sub + s1 + s2 + s3) * lfo * 0.15
        base_r = (sub + s1 + s2 * 0.88 + np.sin(2 * np.pi * (root * 2.0 * 1.418) * t) * 0.55) * lfo * 0.15

    elif mood == "chase_pulse":
        beat = np.maximum(0.0, np.sin(2 * np.pi * 2.05 * t)) ** 3
        sub = np.sin(2 * np.pi * root * t) * (0.45 + 0.55 * beat)
        mid = np.sin(2 * np.pi * (root * 3.0) * t) * beat * 0.35
        grit = _bandpass_approx(rng.standard_normal(n).astype(np.float32), 16, 120) * beat * 0.13
        base_l = (sub + mid + grit) * 0.22
        base_r = (sub + mid * 0.9 - grit) * 0.22

    elif mood == "tragic_haunting":
        notes = [root * 4.0, root * 4.757, root * 6.0, root * 5.339]
        melody = np.zeros(n, dtype=np.float32)
        cursor = 0.4
        idx = 0
        while cursor < actual_dur:
            freq = notes[idx % len(notes)]
            s_i = int(cursor * SR)
            note_len = min(int(3.0 * SR), n - s_i)
            if note_len > 100:
                nt = np.linspace(0.0, note_len / SR, note_len, dtype=np.float32)
                env = np.exp(-1.3 * nt) * (1.0 - np.exp(-38.0 * nt))
                tone = (np.sin(2 * np.pi * freq * nt) + 0.32 * np.sin(2 * np.pi * freq * 2.0 * nt)) * env
                melody[s_i : s_i + note_len] += tone * 0.19
            cursor += 2.4
            idx += 1
        pad = np.sin(2 * np.pi * root * t) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.08 * t)) * 0.15
        base_l = pad + melody
        base_r = pad + np.roll(melody, int(0.035 * SR)) * 0.92

    elif mood == "deep_silence_build":
        climb = np.linspace(0.35, 1.0, n, dtype=np.float32)
        sub = np.sin(2 * np.pi * (root * 0.90) * t) * climb * 0.16
        air = _smooth_filter(rng.standard_normal(n).astype(np.float32), 85) * climb * 0.09
        base_l = sub + air
        base_r = sub - air * 0.8

    elif mood == "climax_dread":
        swell = 0.58 + 0.42 * np.sin(2 * np.pi * 0.24 * t)
        drone = np.tanh((np.sin(2 * np.pi * root * t) + 0.65 * np.sin(2 * np.pi * root * 1.5 * t)) * 1.8) * 0.19
        shimmer = np.sin(2 * np.pi * (root * 6.0 + 18.0 * (t / max(1.0, actual_dur))) * t) * swell * 0.11
        base_l = drone + shimmer
        base_r = drone + np.sin(2 * np.pi * (root * 6.06 + 18.0 * (t / max(1.0, actual_dur))) * t) * swell * 0.11

    else:
        lfo_l = 0.60 + 0.40 * np.sin(2 * np.pi * 0.10 * t)
        lfo_r = 0.60 + 0.40 * np.sin(2 * np.pi * 0.12 * t + 1.1)
        d1 = np.sin(2 * np.pi * root * t) * 0.19
        d2 = np.sin(2 * np.pi * (root * 1.498) * t) * 0.11
        d3 = np.sin(2 * np.pi * (root * 2.828) * t) * 0.07
        base_l = (d1 + d2 + d3) * lfo_l
        base_r = (d1 + d2 * 0.9 + d3 * 1.1) * lfo_r

    fade_n = min(int(1.0 * SR), n // 4)
    if fade_n > 10:
        fin = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        fout = np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
        base_l[:fade_n] *= fin
        base_r[:fade_n] *= fin
        base_l[-fade_n:] *= fout
        base_r[-fade_n:] *= fout

    return _match_length(base_l, n), _match_length(base_r, n)


def synthesize_sfx_layer(
    duration_sec: float,
    sfx_cues: list[str],
    scare_peak_pct: float,
    scene_id: int,
    target_samples: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    n = max(1, int(target_samples) if target_samples is not None else int(round(duration_sec * SR)))
    actual_dur = n / float(SR)
    t = np.linspace(0.0, actual_dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(scene_id * 7919 + 313)

    sfx_l = np.zeros(n, dtype=np.float32)
    sfx_r = np.zeros(n, dtype=np.float32)

    for cue in sfx_cues:
        if cue == "wind_howl":
            noise = rng.standard_normal(n).astype(np.float32)
            wind = _bandpass_approx(noise, 18, 140)
            gust = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.13 * t + scene_id)) ** 2
            howl = np.sin(2 * np.pi * (240 + 55 * np.sin(2 * np.pi * 0.16 * t)) * t) * gust * 0.035
            sfx_l += (wind * gust * 0.20) + howl
            sfx_r += np.roll(wind * gust * 0.20, int(0.025 * SR)) + howl * 0.85

        elif cue == "night_crickets":
            chirp_gate = (np.sin(2 * np.pi * 1.4 * t) > 0.35).astype(np.float32)
            pulse = (0.5 + 0.5 * np.sin(2 * np.pi * 24.0 * t)) * chirp_gate
            tone = np.sin(2 * np.pi * 4350.0 * t) * pulse * 0.025
            sfx_l += tone * 0.8
            sfx_r += np.roll(tone, int(0.18 * SR)) * 1.0

        elif cue == "rain_storm":
            rain = _bandpass_approx(rng.standard_normal(n).astype(np.float32), 4, 32) * 0.16
            sfx_l += rain
            sfx_r += _bandpass_approx(rng.standard_normal(n).astype(np.float32), 4, 32) * 0.16

        elif cue == "thunder_distant":
            for pos in [0.22, 0.68]:
                s_i = int(actual_dur * pos * SR)
                t_len = min(int(4.0 * SR), n - s_i)
                if t_len > 200:
                    nt = np.linspace(0.0, t_len / SR, t_len, dtype=np.float32)
                    rumble = _smooth_filter(rng.standard_normal(t_len).astype(np.float32), 95)
                    env = np.exp(-0.85 * nt) * (1.0 - np.exp(-14.0 * nt))
                    th = rumble * env * 0.90
                    sfx_l[s_i : s_i + t_len] += th
                    sfx_r[s_i : s_i + t_len] += np.roll(th, int(0.04 * SR))

        elif cue in ("heartbeat_slow", "heartbeat_fast"):
            bpm = 66.0 if cue == "heartbeat_slow" else 116.0
            period = 60.0 / bpm
            cur = 0.5
            while cur < actual_dur - 0.5:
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
            cur = 1.0
            side = 0
            while cur < actual_dur - 1.0:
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
                cur += 0.72
                side += 1

        elif cue == "creaking_door":
            s_i = int(actual_dur * 0.38 * SR)
            c_len = min(int(1.6 * SR), n - s_i)
            if c_len > 100:
                ct = np.linspace(0.0, c_len / SR, c_len, dtype=np.float32)
                freq = 310.0 + 140.0 * np.sin(2 * np.pi * 0.8 * ct) + 35.0 * np.sin(2 * np.pi * 17.0 * ct)
                creak = np.tanh(np.sin(2 * np.pi * np.cumsum(freq) / SR) * 2.2) * np.sin(np.pi * ct / (c_len / SR)) * 0.12
                sfx_l[s_i : s_i + c_len] += creak * 0.6
                sfx_r[s_i : s_i + c_len] += creak

        elif cue == "eerie_anklets":
            cur = 2.2
            while cur < actual_dur - 1.5:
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
            while cur < actual_dur - 0.5:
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
            s_i = int(actual_dur * 0.52 * SR)
            w_len = min(int(2.4 * SR), n - s_i)
            if w_len > 100:
                wt = np.linspace(0.0, w_len / SR, w_len, dtype=np.float32)
                w_noise = _bandpass_approx(rng.standard_normal(w_len).astype(np.float32), 7, 38)
                w_env = np.sin(np.pi * wt / (w_len / SR)) * (0.5 + 0.5 * np.sin(2 * np.pi * 6.5 * wt))
                sfx_l[s_i : s_i + w_len] += w_noise * w_env * 0.18
                sfx_r[s_i : s_i + w_len] += np.roll(w_noise * w_env * 0.18, int(0.05 * SR))

        elif cue == "scare_sting_riser":
            peak_pos = scare_peak_pct if 0.15 <= scare_peak_pct <= 0.90 else 0.72
            peak_i = max(0, min(n, int(actual_dur * peak_pos * SR)))
            rise_len = min(int(2.2 * SR), peak_i)
            if rise_len > 200:
                rt = np.linspace(0.0, 1.0, rise_len, dtype=np.float32)
                freq = 140.0 + 980.0 * (rt ** 2)
                riser = np.sin(2 * np.pi * np.cumsum(freq) / SR) * (rt ** 1.6) * 0.24
                sfx_l[peak_i - rise_len : peak_i] += riser
                sfx_r[peak_i - rise_len : peak_i] += riser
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

    return _match_length(sfx_l, n), _match_length(sfx_r, n)


def mix_scene_audio(voice_wav: Path, out_mix_wav: Path, d_meta: dict) -> None:
    voice = _read_mono_wav(voice_wav)
    n = len(voice)
    actual_dur = n / float(SR)

    bgm_l, bgm_r = synthesize_horror_bgm(
        actual_dur, d_meta.get("bgm_mood", "eerie_musicbox"), d_meta["scene_id"], target_samples=n
    )
    sfx_l, sfx_r = synthesize_sfx_layer(
        actual_dur,
        d_meta.get("sfx_cues", ["wind_howl"]),
        float(d_meta.get("scare_peak_at_percent", 0.0)),
        d_meta["scene_id"],
        target_samples=n,
    )

    # Strictly enforce exact sample length n across every audio track
    voice = _match_length(voice, n)
    bgm_l = _match_length(bgm_l, n)
    bgm_r = _match_length(bgm_r, n)
    sfx_l = _match_length(sfx_l, n)
    sfx_r = _match_length(sfx_r, n)

    bgm_db = float(d_meta.get("bgm_volume_db", -13.5))
    bgm_gain = 10.0 ** (max(-20.0, min(-9.0, bgm_db)) / 20.0)

    speech_env = _match_length(_smooth_filter(np.abs(voice), int(0.32 * SR)), n)
    speech_mask = np.clip(speech_env * 13.0, 0.0, 1.0)
    duck_curve = _match_length((1.0 - 0.44 * speech_mask) * bgm_gain, n)

    if "dead_silence_drop" in d_meta.get("sfx_cues", []):
        peak = float(d_meta.get("scare_peak_at_percent", 0.72))
        if peak < 0.2 or peak > 0.92:
            peak = 0.72
        drop_end = max(0, min(n, int(n * peak)))
        drop_start = max(0, drop_end - int(1.6 * SR))
        duck_curve[drop_start:drop_end] *= 0.08
        sfx_l[drop_start:drop_end] *= 0.12
        sfx_r[drop_start:drop_end] *= 0.12

    mix_l = voice * 0.94 + bgm_l * duck_curve + sfx_l * 0.76
    mix_r = voice * 0.94 + bgm_r * duck_curve + sfx_r * 0.76

    _write_stereo_wav(out_mix_wav, mix_l, mix_r, sr=SR)


def assemble_master_video() -> Path:
    direction = json.loads((WORK_DIR / "02_direction_plan.json").read_text(encoding="utf-8"))
    timeline = json.loads((WORK_DIR / "03_audio_timeline.json").read_text(encoding="utf-8"))

    mc = direction["master_config"]
    edit_style = mc.get("EDITING_STYLE", {})
    edit_code = edit_style.get("code", "EDIT-CINEMA-SLOWBURN")
    dir_map = {int(d["scene_id"]): d for d in direction["scene_directions"]}

    fade_map = {
        "EDIT-CINEMA-SLOWBURN": (0.45, 0.50),
        "EDIT-PSYCH-PULSE":     (0.22, 0.26),
        "EDIT-NOIR-GRAPHIC":    (0.18, 0.22),
        "EDIT-DOCU-TRUECASE":   (0.35, 0.40),
    }
    fade_in_d, fade_out_d = fade_map.get(edit_code, (0.35, 0.40))

    muxed_dir = WORK_DIR / "muxed_scenes"
    muxed_dir.mkdir(parents=True, exist_ok=True)
    concat_entries = []

    print(
        f"[05_Mixer] Mixing {len(timeline['scenes'])} crisp 30-FPS clean scenes with continuous horror BGM/SFX "
        f"(Edit: {edit_code}, Captions: OFF)..."
    )

    for sc in timeline["scenes"]:
        sid = int(sc["scene_id"])
        scene_mp4 = SCENES_DIR / f"scene_{sid:02d}.mp4"
        voice_wav = AUDIO_DIR / sc["voice_wav"]
        if not scene_mp4.exists() or not voice_wav.exists():
            raise FileNotFoundError(f"Missing video or voice asset for Scene {sid:02d}!")

        mix_wav = AUDIO_DIR / f"scene_{sid:02d}_mix.wav"
        muxed_mp4 = muxed_dir / f"scene_{sid:02d}_muxed.mp4"
        d_meta = dir_map.get(sid, {"scene_id": sid, "bgm_mood": "eerie_musicbox", "sfx_cues": ["wind_howl"]})

        mix_scene_audio(voice_wav, mix_wav, d_meta)

        dur = float(sc["duration_sec"])
        fade_out_st = max(0.2, round(dur - fade_out_d, 3))
        vf = f"fade=t=in:st=0:d={fade_in_d},fade=t=out:st={fade_out_st}:d={fade_out_d}"

        cmd_mux = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(scene_mp4),
            "-i", str(mix_wav),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-shortest",
            str(muxed_mp4),
        ]
        subprocess.run(cmd_mux, check=True)
        concat_entries.append(f"file '{muxed_mp4.resolve().as_posix()}'")
        print(f"    -> Scene {sid:02d} crisp audio-visual mux complete ({round(dur, 1)}s)")

    concat_file = WORK_DIR / "concat_list.txt"
    concat_file.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")

    raw_master = WORK_DIR / "master_joined.mp4"
    print("[05_Mixer] Joining all 30-FPS scenes into seamless clean film...")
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

    final_mp4 = OUTPUT_DIR / "final_horror_master.mp4"
    print("[05_Mixer] Mastering final crisp 30-FPS YouTube MP4 (Lossless Video + -14 LUFS Audio)...")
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

    raw_master.unlink(missing_ok=True)
    size_mb = round(final_mp4.stat().st_size / (1024 * 1024), 2)
    print(f"[05_Mixer] V2 CRISP MASTER VIDEO READY -> {final_mp4} ({size_mb} MB)")
    return final_mp4


if __name__ == "__main__":
    assemble_master_video()
