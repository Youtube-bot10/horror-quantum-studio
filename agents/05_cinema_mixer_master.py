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
    load_story_memory,
    save_story_memory,
)

SR = 44100


def _match_length(arr: np.ndarray, n: int) -> np.ndarray:
    """Guarantees exact 1D array length n (prevents broadcast mismatch errors)."""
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
# 1. CONTINUOUS SUBTLE HORROR SUSPENSE BGM (100% COPYRIGHT-FREE)
# ==============================================================================
def synthesize_horror_bgm(
    duration_sec: float, mood: str, scene_id: int, target_samples: int
) -> tuple[np.ndarray, np.ndarray]:
    n = max(1, int(target_samples))
    actual_dur = n / float(SR)
    t = np.linspace(0.0, actual_dur, n, endpoint=False, dtype=np.float32)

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
            note_len = min(int(2.2 * SR), n - s_i)
            if note_len > 100:
                nt = np.linspace(0.0, note_len / SR, note_len, dtype=np.float32)
                env = np.exp(-2.2 * nt) * (1.0 - np.exp(-55.0 * nt))
                tone = (
                    np.sin(2 * np.pi * freq * detune * nt)
                    + 0.28 * np.sin(2 * np.pi * freq * 2.0 * nt)
                ) * env * 0.12
                if idx % 2 == 0:
                    bell_l[s_i : s_i + note_len] += tone
                    bell_r[s_i : s_i + note_len] += tone * 0.72
                else:
                    bell_l[s_i : s_i + note_len] += tone * 0.72
                    bell_r[s_i : s_i + note_len] += tone
            cursor += 1.55 if (idx % 4 != 3) else 2.35
            idx += 1

        pad_lfo = 0.62 + 0.38 * np.sin(2 * np.pi * 0.10 * t)
        pad = (
            np.sin(2 * np.pi * root * t) * 0.16
            + np.sin(2 * np.pi * (root * 1.498) * t) * 0.08
        ) * pad_lfo
        base_l = pad + bell_l
        base_r = pad + np.roll(bell_r, int(0.04 * SR))

    elif mood == "tense_strings":
        lfo = 0.58 + 0.42 * np.sin(2 * np.pi * 0.15 * t + scene_id)
        s1 = np.sin(2 * np.pi * root * 2.0 * t)
        s2 = np.sin(2 * np.pi * (root * 2.0 * 1.059) * t + 0.3) * 0.75
        sub = np.sin(2 * np.pi * root * t) * 0.82
        base_l = (sub + s1 + s2) * lfo * 0.14
        base_r = (sub + s1 + s2 * 0.88) * lfo * 0.14

    elif mood == "chase_pulse":
        beat = np.maximum(0.0, np.sin(2 * np.pi * 2.35 * t)) ** 3
        sub = np.sin(2 * np.pi * root * t) * (0.45 + 0.55 * beat)
        mid = np.sin(2 * np.pi * (root * 3.0) * t) * beat * 0.34
        base_l = (sub + mid) * 0.22
        base_r = (sub + mid * 0.9) * 0.22

    elif mood == "climax_dread":
        swell = 0.58 + 0.42 * np.sin(2 * np.pi * 0.24 * t)
        drone = np.tanh((np.sin(2 * np.pi * root * t) + 0.6 * np.sin(2 * np.pi * root * 1.5 * t)) * 1.7) * 0.18
        shimmer = np.sin(2 * np.pi * (root * 6.0 + 16.0 * (t / max(1.0, actual_dur))) * t) * swell * 0.10
        base_l = drone + shimmer
        base_r = drone + np.sin(2 * np.pi * (root * 6.06 + 16.0 * (t / max(1.0, actual_dur))) * t) * swell * 0.10

    else:
        lfo_l = 0.60 + 0.40 * np.sin(2 * np.pi * 0.10 * t)
        lfo_r = 0.60 + 0.40 * np.sin(2 * np.pi * 0.12 * t + 1.1)
        d1 = np.sin(2 * np.pi * root * t) * 0.18
        d2 = np.sin(2 * np.pi * (root * 1.498) * t) * 0.10
        base_l = (d1 + d2) * lfo_l
        base_r = (d1 + d2 * 0.9) * lfo_r

    fade_n = min(int(0.8 * SR), n // 4)
    if fade_n > 10:
        fin = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        fout = np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
        base_l[:fade_n] *= fin
        base_r[:fade_n] *= fin
        base_l[-fade_n:] *= fout
        base_r[-fade_n:] *= fout

    return _match_length(base_l, n), _match_length(base_r, n)


# ==============================================================================
# 2. EXACT-TIMESTAMP ACTION & CHASE SFX INJECTOR
# ==============================================================================
def _inject_beat_sfx(
    sfx_l: np.ndarray,
    sfx_r: np.ndarray,
    sound_name: str,
    start_sec: float,
    end_sec: float,
    rng: np.random.Generator,
) -> None:
    n = len(sfx_l)
    s0 = max(0, min(n - 1, int(start_sec * SR)))
    dur_avail = max(0.6, end_sec - start_sec)

    if sound_name == "running_panting_chase":
        # 1) Fast sprinting footsteps (every 0.28s alternating L/R)
        steps = max(4, min(18, int(dur_avail / 0.28)))
        for s in range(steps):
            pos = s0 + int(s * 0.28 * SR)
            f_len = min(int(0.10 * SR), n - pos)
            if f_len > 20:
                ft = np.linspace(0.0, f_len / SR, f_len, dtype=np.float32)
                thud = np.sin(2 * np.pi * (95.0 - 40.0 * ft) * ft) * 0.24
                scuff = _bandpass_approx(rng.standard_normal(f_len).astype(np.float32), 5, 34) * 0.26
                step = (thud + scuff) * np.exp(-28.0 * ft)
                sfx_l[pos : pos + f_len] += step * (1.0 if s % 2 == 0 else 0.65)
                sfx_r[pos : pos + f_len] += step * (0.65 if s % 2 == 0 else 1.0)

        # 2) Realistic panicked human panting breaths (inhale/exhale every 0.55s)
        breaths = max(2, min(10, int(dur_avail / 0.55)))
        for b in range(breaths):
            pos = s0 + int(b * 0.55 * SR)
            b_len = min(int(0.24 * SR), n - pos)
            if b_len > 40:
                bt = np.linspace(0.0, 1.0, b_len, dtype=np.float32)
                raw_n = rng.standard_normal(b_len).astype(np.float32)
                pant = _bandpass_approx(raw_n, 10, 48) * (np.sin(np.pi * bt) ** 1.4) * 0.24
                sfx_l[pos : pos + b_len] += pant
                sfx_r[pos : pos + b_len] += pant

        # 3) Fast adrenaline chase heartbeat underneath
        beats = max(3, min(12, int(dur_avail / 0.44)))
        for b in range(beats):
            pos = s0 + int(b * 0.44 * SR)
            h_len = min(int(0.14 * SR), n - pos)
            if h_len > 20:
                ht = np.linspace(0.0, h_len / SR, h_len, dtype=np.float32)
                thump = np.sin(2 * np.pi * (65.0 - 28.0 * ht) * ht) * np.exp(-24.0 * ht) * 0.34
                sfx_l[pos : pos + h_len] += thump
                sfx_r[pos : pos + h_len] += thump

    elif sound_name == "sudden_riser_hit":
        # 0.7s tense riser building straight into a sharp horror shock impact!
        rise_len = min(int(0.70 * SR), s0)
        if rise_len > 100:
            rt = np.linspace(0.0, 1.0, rise_len, dtype=np.float32)
            freq = 160.0 + 1150.0 * (rt ** 2)
            riser = np.sin(2 * np.pi * np.cumsum(freq) / SR) * (rt ** 1.7) * 0.22
            sfx_l[s0 - rise_len : s0] += riser
            sfx_r[s0 - rise_len : s0] += riser
        hit_len = min(int(1.6 * SR), n - s0)
        if hit_len > 100:
            ht = np.linspace(0.0, hit_len / SR, hit_len, dtype=np.float32)
            slam = (
                np.sin(2 * np.pi * (92.0 - 52.0 * np.minimum(ht, 1.0)) * ht) * 0.52
                + np.sin(2 * np.pi * 760.0 * ht) * 0.18
                + np.sin(2 * np.pi * 808.0 * ht) * 0.16
            ) * np.exp(-2.8 * ht)
            sfx_l[s0 : s0 + hit_len] += slam
            sfx_r[s0 : s0 + hit_len] += slam

    elif sound_name == "door_knock":
        for k in range(3):
            pos = s0 + int(k * 0.28 * SR)
            k_len = min(int(0.14 * SR), n - pos)
            if k_len > 20:
                kt = np.linspace(0.0, k_len / SR, k_len, dtype=np.float32)
                knock = (
                    np.sin(2 * np.pi * (165.0 - 55.0 * kt) * kt) * 0.55
                    + _bandpass_approx(rng.standard_normal(k_len).astype(np.float32), 4, 24) * 0.25
                ) * np.exp(-32.0 * kt)
                sfx_l[pos : pos + k_len] += knock * 0.85
                sfx_r[pos : pos + k_len] += knock

    elif sound_name == "window_tap":
        for k in range(2):
            pos = s0 + int(k * 0.32 * SR)
            k_len = min(int(0.09 * SR), n - pos)
            if k_len > 20:
                kt = np.linspace(0.0, k_len / SR, k_len, dtype=np.float32)
                tap = (np.sin(2 * np.pi * 1350.0 * kt) + 0.5 * np.sin(2 * np.pi * 2480.0 * kt)) * np.exp(-52.0 * kt) * 0.32
                sfx_l[pos : pos + k_len] += tap * 0.7
                sfx_r[pos : pos + k_len] += tap

    elif sound_name == "object_drop":
        k_len = min(int(1.1 * SR), n - s0)
        if k_len > 100:
            kt = np.linspace(0.0, k_len / SR, k_len, dtype=np.float32)
            clang = (
                np.sin(2 * np.pi * 1840.0 * kt) * 0.35
                + np.sin(2 * np.pi * 2790.0 * kt) * 0.28
                + np.sin(2 * np.pi * 4120.0 * kt) * 0.22
            ) * np.exp(-4.2 * kt) * 0.45
            sfx_l[s0 : s0 + k_len] += clang
            sfx_r[s0 : s0 + k_len] += clang * 0.85

    elif sound_name == "door_creak":
        c_len = min(int(1.6 * SR), n - s0)
        if c_len > 100:
            ct = np.linspace(0.0, c_len / SR, c_len, dtype=np.float32)
            freq = 290.0 + 145.0 * np.sin(2 * np.pi * 0.85 * ct) + 32.0 * np.sin(2 * np.pi * 19.0 * ct)
            creak = np.tanh(np.sin(2 * np.pi * np.cumsum(freq) / SR) * 2.1) * np.sin(np.pi * ct / (c_len / SR)) * 0.16
            sfx_l[s0 : s0 + c_len] += creak * 0.65
            sfx_r[s0 : s0 + c_len] += creak

    elif sound_name == "thunder_boom":
        t_len = min(int(3.6 * SR), n - s0)
        if t_len > 200:
            nt = np.linspace(0.0, t_len / SR, t_len, dtype=np.float32)
            rumble = _smooth_filter(rng.standard_normal(t_len).astype(np.float32), 85)
            env = np.exp(-0.9 * nt) * (1.0 - np.exp(-18.0 * nt))
            th = rumble * env * 1.05
            sfx_l[s0 : s0 + t_len] += th
            sfx_r[s0 : s0 + t_len] += np.roll(th, int(0.035 * SR))

    elif sound_name == "shock_sting":
        h_len = min(int(1.5 * SR), n - s0)
        if h_len > 100:
            ht = np.linspace(0.0, h_len / SR, h_len, dtype=np.float32)
            boom = (
                np.sin(2 * np.pi * (88.0 - 48.0 * np.minimum(ht, 1.0)) * ht) * 0.48
                + np.sin(2 * np.pi * 740.0 * ht) * 0.16
                + np.sin(2 * np.pi * 786.0 * ht) * 0.15
            ) * np.exp(-2.8 * ht)
            sfx_l[s0 : s0 + h_len] += boom
            sfx_r[s0 : s0 + h_len] += boom

    elif sound_name == "footsteps_slow":
        steps = max(3, min(7, int(dur_avail / 0.65)))
        for s in range(steps):
            pos = s0 + int(s * 0.62 * SR)
            f_len = min(int(0.13 * SR), n - pos)
            if f_len > 20:
                ft = np.linspace(0.0, f_len / SR, f_len, dtype=np.float32)
                step = _bandpass_approx(rng.standard_normal(f_len).astype(np.float32), 6, 42) * np.exp(-24.0 * ft) * 0.28
                sfx_l[pos : pos + f_len] += step * (1.0 if s % 2 == 0 else 0.65)
                sfx_r[pos : pos + f_len] += step * (0.65 if s % 2 == 0 else 1.0)

    elif sound_name == "clock_tick":
        ticks = max(3, min(8, int(dur_avail)))
        for k in range(ticks):
            pos = s0 + int(k * 0.85 * SR)
            k_len = min(int(0.045 * SR), n - pos)
            if k_len > 10:
                kt = np.linspace(0.0, k_len / SR, k_len, dtype=np.float32)
                freq = 1650.0 if k % 2 == 0 else 1280.0
                click = np.sin(2 * np.pi * freq * kt) * np.exp(-85.0 * kt) * 0.22
                sfx_l[pos : pos + k_len] += click
                sfx_r[pos : pos + k_len] += click * 0.85

    elif sound_name == "heartbeat_fast":
        beats = max(4, min(10, int(dur_avail * 1.8)))
        for b in range(beats):
            base_p = s0 + int(b * 0.54 * SR)
            for off, amp in [(0.0, 0.36), (0.19, 0.22)]:
                pos = base_p + int(off * SR)
                b_len = min(int(0.15 * SR), n - pos)
                if b_len > 20:
                    bt = np.linspace(0.0, b_len / SR, b_len, dtype=np.float32)
                    thump = np.sin(2 * np.pi * (62.0 - 24.0 * bt) * bt) * np.exp(-22.0 * bt) * amp
                    sfx_l[pos : pos + b_len] += thump
                    sfx_r[pos : pos + b_len] += thump

    elif sound_name == "anklets_or_bell":
        for k in range(3):
            pos = s0 + int(k * 0.9 * SR)
            a_len = min(int(0.35 * SR), n - pos)
            if a_len > 50:
                at = np.linspace(0.0, a_len / SR, a_len, dtype=np.float32)
                bell = (
                    np.sin(2 * np.pi * 5240.0 * at)
                    + 0.7 * np.sin(2 * np.pi * 6890.0 * at)
                ) * np.exp(-9.0 * at) * 0.08
                sfx_l[pos : pos + a_len] += bell * 0.5
                sfx_r[pos : pos + a_len] += bell

    elif sound_name == "train_or_horn_distant":
        h_len = min(int(2.4 * SR), n - s0)
        if h_len > 100:
            ht = np.linspace(0.0, h_len / SR, h_len, dtype=np.float32)
            env = np.sin(np.pi * ht / (h_len / SR)) ** 0.7
            horn = (np.sin(2 * np.pi * 235.0 * ht) + 0.8 * np.sin(2 * np.pi * 296.0 * ht)) * env * 0.14
            sfx_l[s0 : s0 + h_len] += horn
            sfx_r[s0 : s0 + h_len] += horn * 0.82

    elif sound_name == "whisper_eerie":
        w_len = min(int(2.0 * SR), n - s0)
        if w_len > 100:
            wt = np.linspace(0.0, w_len / SR, w_len, dtype=np.float32)
            w = _bandpass_approx(rng.standard_normal(w_len).astype(np.float32), 7, 36)
            env = np.sin(np.pi * wt / (w_len / SR)) * (0.5 + 0.5 * np.sin(2 * np.pi * 6.5 * wt))
            sfx_l[s0 : s0 + w_len] += w * env * 0.20
            sfx_r[s0 : s0 + w_len] += np.roll(w * env * 0.20, int(0.045 * SR))

    elif sound_name in ("rain_storm", "wind_howl"):
        w_len = min(int(max(2.5, dur_avail) * SR), n - s0)
        if w_len > 100:
            wt = np.linspace(0.0, w_len / SR, w_len, dtype=np.float32)
            env = np.sin(np.pi * wt / (w_len / SR)) ** 0.6
            if sound_name == "rain_storm":
                bed = _bandpass_approx(rng.standard_normal(w_len).astype(np.float32), 4, 30) * env * 0.16
            else:
                bed = _bandpass_approx(rng.standard_normal(w_len).astype(np.float32), 18, 130) * env * 0.22
            sfx_l[s0 : s0 + w_len] += bed
            sfx_r[s0 : s0 + w_len] += np.roll(bed, int(0.025 * SR))


def mix_scene_audio(voice_wav: Path, out_mix_wav: Path, d_meta: dict, dialogues: list, shot_timeline: list) -> None:
    voice = _read_mono_wav(voice_wav)
    n = len(voice)
    actual_dur = n / float(SR)
    sid = int(d_meta["scene_id"])

    # Auto-boost to chase_pulse BGM if this scene contains a chase sequence!
    shot_beats = {sh.get("beat", "") for sh in shot_timeline}
    bgm_mood = d_meta.get("bgm_mood", "eerie_musicbox")
    if any(b in shot_beats for b in ("hero_running_panting", "ghost_chasing_pursuit")):
        bgm_mood = "chase_pulse"

    bgm_l, bgm_r = synthesize_horror_bgm(actual_dur, bgm_mood, sid, target_samples=n)

    rng = np.random.default_rng(sid * 7919 + 313)
    t = np.linspace(0.0, actual_dur, n, endpoint=False, dtype=np.float32)
    ambient = _bandpass_approx(rng.standard_normal(n).astype(np.float32), 20, 140) * 0.045
    sfx_l = ambient.copy()
    sfx_r = np.roll(ambient, int(0.02 * SR))

    if any(b.endswith("_night") for b in shot_beats):
        chirp = (np.sin(2 * np.pi * 1.4 * t) > 0.35).astype(np.float32)
        crk = np.sin(2 * np.pi * 4350.0 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 24.0 * t)) * chirp * 0.015
        sfx_l += crk * 0.8
        sfx_r += np.roll(crk, int(0.15 * SR))

    # Fire every scripted dialogue SFX at exact millisecond!
    for ev in dialogues:
        sname = (ev.get("sfx_sound") or "").strip()
        if sname:
            _inject_beat_sfx(sfx_l, sfx_r, sname, float(ev["start_sec"]), float(ev["end_sec"]), rng)

    # Auto-fire sharp shock sting on EVERY 0.1s ghost flash shot!
    for sh in shot_timeline:
        if sh.get("beat") == "ghost_flash_01s":
            _inject_beat_sfx(sfx_l, sfx_r, "shock_sting", float(sh["start_sec"]), float(sh["end_sec"]), rng)

    voice = _match_length(voice, n)
    bgm_l = _match_length(bgm_l, n)
    bgm_r = _match_length(bgm_r, n)
    sfx_l = _match_length(sfx_l, n)
    sfx_r = _match_length(sfx_r, n)

    bgm_db = float(d_meta.get("bgm_volume_db", -13.5))
    bgm_gain = 10.0 ** (max(-20.0, min(-10.0, bgm_db)) / 20.0)

    speech_env = _match_length(_smooth_filter(np.abs(voice), int(0.30 * SR)), n)
    speech_mask = np.clip(speech_env * 13.0, 0.0, 1.0)
    duck_curve = _match_length((1.0 - 0.45 * speech_mask) * bgm_gain, n)

    mix_l = voice * 0.95 + bgm_l * duck_curve + sfx_l * 0.82
    mix_r = voice * 0.95 + bgm_r * duck_curve + sfx_r * 0.82

    _write_stereo_wav(out_mix_wav, mix_l, mix_r, sr=SR)


def _record_originality_memory() -> None:
    script_path = WORK_DIR / "01b_final_script.json"
    if not script_path.exists():
        return
    try:
        script = json.loads(script_path.read_text(encoding="utf-8"))
        mem = load_story_memory()
        for mem_key, script_key in [
            ("used_archetypes", "story_archetype"),
            ("used_hooks", "hook_style"),
            ("used_twists_styles", "twist_style"),
        ]:
            val = script.get(script_key)
            if val:
                lst = mem.setdefault(mem_key, [])
                if val not in lst[-3:]:
                    lst.append(val)
                mem[mem_key] = lst[-20:]
        save_story_memory(mem)
    except Exception as e:
        print(f"[05_Mixer] Originality memory note: {e}")


def assemble_master_video() -> Path:
    direction = json.loads((WORK_DIR / "02_direction_plan.json").read_text(encoding="utf-8"))
    timeline = json.loads((WORK_DIR / "03_audio_timeline.json").read_text(encoding="utf-8"))

    dir_map = {int(d["scene_id"]): d for d in direction["scene_directions"]}
    muxed_dir = WORK_DIR / "muxed_scenes"
    muxed_dir.mkdir(parents=True, exist_ok=True)
    concat_entries = []

    print(f"[05_Mixer] Mixing {len(timeline['scenes'])} V4 Action-Cut 30-FPS scenes with chase/flash SFX...")

    for sc in timeline["scenes"]:
        sid = int(sc["scene_id"])
        scene_mp4 = SCENES_DIR / f"scene_{sid:02d}.mp4"
        voice_wav = AUDIO_DIR / sc["voice_wav"]
        if not scene_mp4.exists() or not voice_wav.exists():
            raise FileNotFoundError(f"Missing video or voice asset for Scene {sid:02d}!")

        mix_wav = AUDIO_DIR / f"scene_{sid:02d}_mix.wav"
        muxed_mp4 = muxed_dir / f"scene_{sid:02d}_muxed.mp4"
        d_meta = dir_map.get(sid, {"scene_id": sid, "bgm_mood": "eerie_musicbox"})

        mix_scene_audio(voice_wav, mix_wav, d_meta, sc.get("dialogues", []), sc.get("shot_timeline", []))

        dur = float(sc["duration_sec"])
        fade_out_st = max(0.2, round(dur - 0.18, 3))
        vf = f"fade=t=in:st=0:d=0.16,fade=t=out:st={fade_out_st}:d=0.18"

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
        print(f"    -> Scene {sid:02d} V4 chase/action mux complete ({round(dur, 1)}s)")

    concat_file = WORK_DIR / "concat_list.txt"
    concat_file.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")

    raw_master = WORK_DIR / "master_joined.mp4"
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
    print("[05_Mixer] Mastering final crisp V4 30-FPS YouTube MP4 (-14 LUFS Stereo)...")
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
    _record_originality_memory()
    size_mb = round(final_mp4.stat().st_size / (1024 * 1024), 2)
    print(f"[05_Mixer] V4 ACTION-CUT MASTER VIDEO READY -> {final_mp4} ({size_mb} MB)")
    return final_mp4


if __name__ == "__main__":
    assemble_master_video()
