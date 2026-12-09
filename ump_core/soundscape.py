"""Offline deterministic BGM and transition SFX synthesis (no external deps or network)."""
from __future__ import annotations

import array
import math
import struct
import wave
from pathlib import Path
from typing import Any

SAMPLE_RATE = 32_000
CHANNELS = 2
MAX_DURATION_MS = 120_000
MIN_BGM_DURATION_MS = 1_000
MAX_SFX_CUES = 64

_TWO_PI = 2.0 * math.pi

# Musical progressions tuned to remain gentle, warm, and non-competing behind speech.
BGM_MOODS: dict[str, dict[str, Any]] = {
    "calm-explainer": {
        "bpm": 84.0,
        "chords": (
            (261.63, 329.63, 392.00),  # Cmaj
            (196.00, 293.66, 392.00),  # G5/G
            (220.00, 261.63, 329.63),  # Am
            (174.61, 261.63, 349.23),  # F5/F
        ),
        "bass_div": 2.0,
        "pulse_div": 2,
        "pad_gain": 0.48,
        "arp_gain": 0.22,
        "warmth": 0.25,
    },
    "editorial-warm": {
        "bpm": 76.0,
        "chords": (
            (174.61, 220.00, 261.63, 329.63),  # Fmaj7
            (146.83, 220.00, 261.63, 349.23),  # Dm7
            (233.08, 293.66, 349.23, 392.00),  # Bb6
            (196.00, 261.63, 349.23, 392.00),  # Csus4/G
        ),
        "bass_div": 2.0,
        "pulse_div": 1,
        "pad_gain": 0.52,
        "arp_gain": 0.16,
        "warmth": 0.34,
    },
    "tech-pulse": {
        "bpm": 108.0,
        "chords": (
            (220.00, 329.63, 392.00),  # Am7(no3)
            (174.61, 261.63, 329.63),  # Fmaj7
            (261.63, 329.63, 392.00),  # Cmaj
            (196.00, 293.66, 392.00),  # Gsus4
        ),
        "bass_div": 2.0,
        "pulse_div": 4,
        "pad_gain": 0.36,
        "arp_gain": 0.34,
        "warmth": 0.18,
    },
    "upbeat-pop": {
        "bpm": 116.0,
        "chords": (
            (196.00, 246.94, 293.66),  # G
            (146.83, 220.00, 293.66),  # D/D5
            (164.81, 246.94, 329.63),  # Em
            (261.63, 329.63, 392.00),  # C
        ),
        "bass_div": 2.0,
        "pulse_div": 4,
        "pad_gain": 0.38,
        "arp_gain": 0.30,
        "warmth": 0.22,
    },
    "cinematic-subtle": {
        "bpm": 68.0,
        "chords": (
            (146.83, 220.00, 349.23),  # Dm
            (233.08, 293.66, 349.23),  # Bb
            (174.61, 261.63, 349.23),  # F
            (196.00, 261.63, 392.00),  # C/G
        ),
        "bass_div": 2.0,
        "pulse_div": 1,
        "pad_gain": 0.58,
        "arp_gain": 0.14,
        "warmth": 0.30,
    },
}

SFX_KINDS = ("whoosh", "pop", "chime", "tick", "thud")
_SFX_DEFAULT_MS = {
    "whoosh": 360,
    "pop": 140,
    "chime": 480,
    "tick": 80,
    "thud": 220,
}

STYLE_BGM_MOOD: dict[str, str] = {
    "flat-vector": "calm-explainer",
    "minimal-explainer": "calm-explainer",
    "csw-transit-editorial": "calm-explainer",
    "botanical-paper": "editorial-warm",
    "dark-editorial": "editorial-warm",
    "halftone-dossier": "editorial-warm",
    "collage": "editorial-warm",
    "line-art": "editorial-warm",
    "cyber-hud": "tech-pulse",
    "synthwave": "tech-pulse",
    "pixel": "upbeat-pop",
    "bauhaus": "upbeat-pop",
    "kinetic-bold": "upbeat-pop",
    "cel-boil": "upbeat-pop",
    "isometric": "upbeat-pop",
    "paperclip": "upbeat-pop",
    "aurora-glass": "cinematic-subtle",
    "webgl-3d-stage": "cinematic-subtle",
    "liquid": "cinematic-subtle",
    "morph": "cinematic-subtle",
}


def default_bgm_mood(style_id: str | None = None) -> str:
    if isinstance(style_id, str) and style_id in STYLE_BGM_MOOD:
        return STYLE_BGM_MOOD[style_id]
    return "calm-explainer"


def _validate_seed(seed: Any) -> int:
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    return seed


def _lcg_next(state: int) -> tuple[int, float]:
    state = (state * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
    unit = ((state >> 32) & 0xFFFFFFFF) / 2147483648.0 - 1.0
    return state, unit


def _write_stereo_wav(output_path: Path, left: list[float], right: list[float]) -> None:
    n = min(len(left), len(right))
    pcm = array.array("h")
    scale = 32767.0
    append = pcm.append
    for idx in range(n):
        lv = left[idx]
        rv = right[idx]
        li = int(max(-32767, min(32767, round(lv * scale))))
        ri = int(max(-32767, min(32767, round(rv * scale))))
        append(li)
        append(ri)
    with wave.open(str(output_path), "wb") as stream:
        stream.setnchannels(CHANNELS)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(pcm.tobytes())


def _render_bgm_loop(spec: dict[str, Any], seed: int) -> tuple[list[float], list[float]]:
    bpm = spec["bpm"]
    chords = spec["chords"]
    beats_per_chord = 4
    chord_frames = max(1, round((beats_per_chord * 60.0 / bpm) * SAMPLE_RATE))
    loop_frames = chord_frames * len(chords)
    fade_edge = min(chord_frames // 6, int(0.065 * SAMPLE_RATE))

    # Quantize harmonic variation strictly by seed so output is reproducible.
    transpose = 1.0 + (((seed % 5) - 2) * 0.0297)  # gentle +/- 1 semitone shift
    pulse_div = spec["pulse_div"]
    pulse_frames = max(1, chord_frames // (beats_per_chord * pulse_div))
    pad_gain = spec["pad_gain"]
    arp_gain = spec["arp_gain"]
    warmth = spec["warmth"]

    left = [0.0] * loop_frames
    right = [0.0] * loop_frames

    for c_idx, raw_chord in enumerate(chords):
        chord = tuple(f * transpose for f in raw_chord)
        bass_f = chord[0] / spec["bass_div"]
        offset = c_idx * chord_frames
        inv_chord_dur = 1.0 / chord_frames
        notes_n = len(chord)
        for i in range(chord_frames):
            t = i / SAMPLE_RATE
            # Smooth raised-cosine pad envelope at chord transitions (also ensures seamless loop wrap).
            if i < fade_edge:
                env = 0.5 - 0.5 * math.cos(math.pi * i / fade_edge)
            elif i > chord_frames - fade_edge:
                env = 0.5 - 0.5 * math.cos(math.pi * (chord_frames - i) / fade_edge)
            else:
                env = 1.0

            # Warm stereo pad with subtle detune and gentle 2nd harmonic warmth.
            pad_l = math.sin(_TWO_PI * bass_f * t) * 0.55 + math.sin(_TWO_PI * bass_f * 2.0 * t) * (warmth * 0.18)
            pad_r = pad_l
            for n_idx, freq in enumerate(chord):
                det = 1.0018 if (n_idx % 2 == 0) else 0.9982
                w1 = math.sin(_TWO_PI * freq * t)
                w2 = math.sin(_TWO_PI * (freq * det) * t)
                if n_idx % 2 == 0:
                    pad_l += w1 * 0.28 + w2 * 0.12
                    pad_r += w1 * 0.14 + w2 * 0.26
                else:
                    pad_l += w1 * 0.14 + w2 * 0.26
                    pad_r += w1 * 0.28 + w2 * 0.12

            # Soft plucked beat arpeggio.
            pulse_step = i // pulse_frames
            pulse_pos = (i % pulse_frames) / SAMPLE_RATE
            arp_freq = chord[(pulse_step + (seed & 3)) % notes_n] * 2.0
            arp_env = math.exp(-pulse_pos * (7.0 + pulse_div * 1.4)) * (1.0 - math.exp(-pulse_pos * 180.0))
            arp = (math.sin(_TWO_PI * arp_freq * t) + 0.15 * math.sin(_TWO_PI * arp_freq * 2.0 * t)) * arp_env

            # Pan arpeggio subtly across beats for gentle spatial width.
            pan = 0.5 + 0.18 * (1 if (pulse_step % 2 == 0) else -1)
            breath = 0.88 + 0.12 * math.sin(_TWO_PI * i * inv_chord_dur)
            sample_l = (pad_l * pad_gain * env + arp * arp_gain * (1.1 - pan)) * breath
            sample_r = (pad_r * pad_gain * env + arp * arp_gain * (0.1 + pan)) * breath
            left[offset + i] = sample_l
            right[offset + i] = sample_r

    peak = max(
        max((abs(v) for v in left), default=1e-6),
        max((abs(v) for v in right), default=1e-6),
        1e-6,
    )
    # Target ~-18 dBFS peak so BGM never overwhelms speech.
    target = 0.125 / peak
    for i in range(loop_frames):
        left[i] *= target
        right[i] *= target
    return left, right


def synthesize_bgm(
    output_path: Path | str,
    *,
    duration_ms: int,
    mood: str = "calm-explainer",
    seed: int = 1,
) -> dict[str, Any]:
    if type(duration_ms) is not int or not MIN_BGM_DURATION_MS <= duration_ms <= MAX_DURATION_MS:
        raise ValueError(f"duration_ms must be an integer between {MIN_BGM_DURATION_MS} and {MAX_DURATION_MS}")
    if not isinstance(mood, str) or mood not in BGM_MOODS:
        raise ValueError(f"unsupported BGM mood: {mood}")
    _validate_seed(seed)

    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    loop_l, loop_r = _render_bgm_loop(BGM_MOODS[mood], seed)
    loop_len = len(loop_l)
    total_frames = max(1, round(duration_ms * SAMPLE_RATE / 1000))

    # Build interleaved PCM frames cleanly with fast tiled copying plus smooth fade-in/out.
    fade_in = min(total_frames // 4, int(0.45 * SAMPLE_RATE))
    fade_out = min(total_frames // 4, int(0.65 * SAMPLE_RATE))
    scale = 32767.0
    loop_pcm = array.array("h")
    append = loop_pcm.append
    for idx in range(loop_len):
        append(int(max(-32767, min(32767, round(loop_l[idx] * scale)))))
        append(int(max(-32767, min(32767, round(loop_r[idx] * scale)))))
    loop_bytes = loop_pcm.tobytes()
    loop_byte_len = len(loop_bytes)

    repeats, rem_frames = divmod(total_frames, loop_len)
    out_buf = bytearray(loop_bytes * repeats + loop_bytes[: rem_frames * 4])

    # Apply smooth cosine fade-in at start and fade-out at end directly on PCM samples.
    for i in range(fade_in):
        gain = 0.5 - 0.5 * math.cos(math.pi * i / fade_in)
        pos = i * 4
        li, ri = struct.unpack_from("<hh", out_buf, pos)
        struct.pack_into("<hh", out_buf, pos, int(round(li * gain)), int(round(ri * gain)))
    for k in range(fade_out):
        i = total_frames - fade_out + k
        gain = 0.5 + 0.5 * math.cos(math.pi * k / fade_out)
        pos = i * 4
        li, ri = struct.unpack_from("<hh", out_buf, pos)
        struct.pack_into("<hh", out_buf, pos, int(round(li * gain)), int(round(ri * gain)))

    assert len(out_buf) == total_frames * 4 and loop_byte_len > 0
    with wave.open(str(target_path), "wb") as stream:
        stream.setnchannels(CHANNELS)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(bytes(out_buf))

    return {
        "mood": mood,
        "seed": seed,
        "duration_ms": duration_ms,
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
    }


def _render_sfx_buffers(kind: str, *, duration_ms: int | None = None, seed: int = 1) -> tuple[list[float], list[float], int]:
    if not isinstance(kind, str) or kind not in SFX_KINDS:
        raise ValueError(f"unsupported SFX kind: {kind}")
    _validate_seed(seed)
    ms = _SFX_DEFAULT_MS[kind] if duration_ms is None else duration_ms
    if type(ms) is not int or not 40 <= ms <= 5000:
        raise ValueError("SFX duration_ms must be an integer between 40 and 5000")

    n = max(1, round(ms * SAMPLE_RATE / 1000))
    left = [0.0] * n
    right = [0.0] * n
    pitch_jit = 1.0 + (((seed % 5) - 2) * 0.025)
    state = (seed * 0x9E3779B97F4A7C15 + 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF

    if kind == "whoosh":
        lp = 0.0
        phase = 0.0
        for i in range(n):
            u = i / max(1, n - 1)
            env = math.sin(math.pi * u) ** 1.6
            state, noise = _lcg_next(state)
            alpha = 0.05 + 0.35 * math.sin(math.pi * u)
            lp = lp + alpha * (noise - lp)
            freq = (120.0 + 340.0 * math.sin(math.pi * u)) * pitch_jit
            phase += _TWO_PI * freq / SAMPLE_RATE
            val = (lp * 0.55 + math.sin(phase) * 0.25) * env * 0.72
            pan = 0.25 + 0.5 * u
            left[i] = val * (1.1 - pan)
            right[i] = val * (0.1 + pan)
    elif kind == "pop":
        phase = 0.0
        for i in range(n):
            t = i / SAMPLE_RATE
            u = i / max(1, n - 1)
            freq = (200.0 + 580.0 * math.exp(-u * 6.5)) * pitch_jit
            phase += _TWO_PI * freq / SAMPLE_RATE
            env = math.exp(-u * 5.2) * (1.0 - math.exp(-i / max(1.0, 0.004 * SAMPLE_RATE)))
            click = math.sin(_TWO_PI * 1900.0 * t) * math.exp(-t * 140.0) * 0.25
            val = (math.sin(phase) * env * 0.65 + click) * 0.85
            left[i] = val
            right[i] = val
    elif kind == "chime":
        freqs = (1046.50 * pitch_jit, 1318.51 * pitch_jit, 1567.98 * pitch_jit)
        delay = round(0.006 * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            u = i / max(1, n - 1)
            attack = 1.0 - math.exp(-t * 420.0)
            env = math.exp(-u * 4.8) * attack
            val = (
                0.50 * math.sin(_TWO_PI * freqs[0] * t)
                + 0.32 * math.sin(_TWO_PI * freqs[1] * t)
                + 0.22 * math.sin(_TWO_PI * freqs[2] * t)
            ) * env * 0.45
            left[i] = val
            if i + delay < n:
                right[i + delay] = val * 0.92
    elif kind == "tick":
        for i in range(n):
            t = i / SAMPLE_RATE
            u = i / max(1, n - 1)
            env = math.exp(-u * 9.5) * (1.0 - math.exp(-i / 6.0))
            val = (0.65 * math.sin(_TWO_PI * 1850.0 * pitch_jit * t) + 0.35 * math.sin(_TWO_PI * 3300.0 * pitch_jit * t)) * env * 0.55
            left[i] = val
            right[i] = val
    elif kind == "thud":
        phase = 0.0
        for i in range(n):
            t = i / SAMPLE_RATE
            u = i / max(1, n - 1)
            freq = (42.0 + 96.0 * math.exp(-u * 8.0)) * pitch_jit
            phase += _TWO_PI * freq / SAMPLE_RATE
            env = math.exp(-u * 5.0) * (1.0 - math.exp(-i / max(1.0, 0.005 * SAMPLE_RATE)))
            val = (0.8 * math.sin(phase) + 0.2 * math.sin(2.0 * phase)) * env * 0.85
            left[i] = val
            right[i] = val

    return left, right, ms


def synthesize_sfx(
    output_path: Path | str,
    *,
    kind: str,
    duration_ms: int | None = None,
    seed: int = 1,
) -> dict[str, Any]:
    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    left, right, resolved_ms = _render_sfx_buffers(kind, duration_ms=duration_ms, seed=seed)
    _write_stereo_wav(target_path, left, right)
    return {
        "kind": kind,
        "seed": seed,
        "duration_ms": resolved_ms,
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
    }


def synthesize_sfx_timeline(
    output_path: Path | str,
    *,
    duration_ms: int,
    cues: list[dict[str, Any]],
    seed: int = 1,
) -> dict[str, Any]:
    if type(duration_ms) is not int or not MIN_BGM_DURATION_MS <= duration_ms <= MAX_DURATION_MS:
        raise ValueError(f"duration_ms must be an integer between {MIN_BGM_DURATION_MS} and {MAX_DURATION_MS}")
    if not isinstance(cues, list) or not 1 <= len(cues) <= MAX_SFX_CUES:
        raise ValueError(f"cues must contain between 1 and {MAX_SFX_CUES} items")
    _validate_seed(seed)

    parsed_cues: list[tuple[int, str, float]] = []
    allowed_keys = {"at_ms", "kind", "gain_db"}
    for idx, cue in enumerate(cues):
        if not isinstance(cue, dict) or not {"at_ms", "kind"} <= set(cue) or set(cue) - allowed_keys:
            raise ValueError(f"sfx cue #{idx} must contain at_ms, kind, and optional gain_db")
        at_ms = cue["at_ms"]
        kind = cue["kind"]
        if type(at_ms) is not int or not 0 <= at_ms < duration_ms:
            raise ValueError(f"sfx cue #{idx} at_ms must be between 0 and {duration_ms - 1}")
        if not isinstance(kind, str) or kind not in SFX_KINDS:
            raise ValueError(f"sfx cue #{idx} has unsupported kind: {kind}")
        raw_gain = cue.get("gain_db", -3.0)
        if type(raw_gain) is int:
            gain_db = float(raw_gain)
        elif type(raw_gain) is float and math.isfinite(raw_gain):
            gain_db = raw_gain
        else:
            raise ValueError(f"sfx cue #{idx} gain_db must be a finite number")
        if not -24.0 <= gain_db <= 6.0:
            raise ValueError(f"sfx cue #{idx} gain_db must be between -24 and 6")
        parsed_cues.append((at_ms, kind, gain_db))

    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    total_frames = max(1, round(duration_ms * SAMPLE_RATE / 1000))
    mix_l = [0.0] * total_frames
    mix_r = [0.0] * total_frames

    cache: dict[tuple[str, int], tuple[list[float], list[float]]] = {}
    for idx, (at_ms, kind, gain_db) in enumerate(parsed_cues):
        cue_seed = seed + idx
        key = (kind, cue_seed)
        if key not in cache:
            sl, sr, _ = _render_sfx_buffers(kind, seed=cue_seed)
            cache[key] = (sl, sr)
        else:
            sl, sr = cache[key]
        amp = (10.0 ** (gain_db / 20.0)) * 0.65
        start_frame = round(at_ms * SAMPLE_RATE / 1000)
        limit = min(len(sl), total_frames - start_frame)
        for j in range(limit):
            mix_l[start_frame + j] += sl[j] * amp
            mix_r[start_frame + j] += sr[j] * amp

    # Soft limiting only on active regions prevents clipping when cues overlap.
    for i in range(total_frames):
        lv = mix_l[i]
        rv = mix_r[i]
        if lv != 0.0:
            mix_l[i] = math.tanh(lv * 0.95) * 0.85
        if rv != 0.0:
            mix_r[i] = math.tanh(rv * 0.95) * 0.85

    _write_stereo_wav(target_path, mix_l, mix_r)
    return {
        "cue_count": len(parsed_cues),
        "seed": seed,
        "duration_ms": duration_ms,
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
    }
