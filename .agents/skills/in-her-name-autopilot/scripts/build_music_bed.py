"""Synthesize a restrained, seamless loopable felt-piano + low-cello ambient music bed (44.1kHz stereo WAV)."""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

SR = 44100

KEY_PROGRESSIONS = {
    "Dm": {
        "chords": [
            (0.00, 0.27, 73.42), (0.00, 0.27, 110.00),
            (0.25, 0.27, 58.27), (0.25, 0.27, 116.54),
            (0.50, 0.27, 98.00), (0.50, 0.27, 146.83),
            (0.75, 0.26, 55.00), (0.75, 0.26, 110.00),
        ],
        "notes": [
            (0.015, 293.66, 0.00), (0.078, 440.00, -0.15), (0.140, 349.23, 0.15),
            (0.265, 233.08, -0.10), (0.328, 349.23, 0.15), (0.390, 440.00, -0.10),
            (0.515, 293.66, 0.10), (0.578, 392.00, -0.15), (0.640, 349.23, 0.10),
            (0.765, 220.00, 0.00), (0.843, 329.63, -0.10), (0.914, 293.66, 0.00),
        ],
    },
    "Am": {
        "chords": [
            (0.00, 0.27, 55.00), (0.00, 0.27, 110.00),
            (0.25, 0.27, 87.31), (0.25, 0.27, 130.81),
            (0.50, 0.27, 73.42), (0.50, 0.27, 110.00),
            (0.75, 0.26, 82.41), (0.75, 0.26, 123.47),
        ],
        "notes": [
            (0.015, 220.00, 0.00), (0.078, 329.63, -0.15), (0.140, 261.63, 0.15),
            (0.265, 349.23, -0.10), (0.328, 261.63, 0.15), (0.390, 329.63, -0.10),
            (0.515, 293.66, 0.10), (0.578, 261.63, -0.15), (0.640, 220.00, 0.10),
            (0.765, 164.81, 0.00), (0.843, 246.94, -0.10), (0.914, 220.00, 0.00),
        ],
    },
    "Cm": {
        "chords": [
            (0.00, 0.27, 65.41), (0.00, 0.27, 98.00),
            (0.25, 0.27, 103.83), (0.25, 0.27, 155.56),
            (0.50, 0.27, 87.31), (0.50, 0.27, 130.81),
            (0.75, 0.26, 98.00), (0.75, 0.26, 146.83),
        ],
        "notes": [
            (0.015, 261.63, 0.00), (0.078, 392.00, -0.15), (0.140, 311.13, 0.15),
            (0.265, 415.30, -0.10), (0.328, 311.13, 0.15), (0.390, 392.00, -0.10),
            (0.515, 349.23, 0.10), (0.578, 311.13, -0.15), (0.640, 261.63, 0.10),
            (0.765, 196.00, 0.00), (0.843, 293.66, -0.10), (0.914, 261.63, 0.00),
        ],
    },
}


def soft_felt_piano_note(freq: float, dur_s: float, sr: int = SR, amp: float = 0.25) -> np.ndarray:
    n = int(dur_s * sr)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    attack = np.minimum(1.0, t / 0.045)
    decay = np.exp(-t * 1.15)
    sig = (
        0.72 * np.sin(2.0 * np.pi * freq * t)
        + 0.20 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t * 1.8)
        + 0.08 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t * 2.6)
    )
    return (sig * attack * decay * amp).astype(np.float64)


def low_cello_pad(duration_s: float, chord_seq: list[tuple[float, float, float]], sr: int = SR) -> np.ndarray:
    n = int(duration_s * sr)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    for start_frac, dur_frac, freq in chord_seq:
        i0 = int(start_frac * duration_s * sr)
        length = min(int(dur_frac * duration_s * sr), n - i0)
        if length <= 0:
            continue
        t = np.linspace(0.0, length / sr, length, endpoint=False)
        fade = np.sin(np.pi * np.clip(t / (length / sr), 0.0, 1.0)) ** 1.3
        s1 = (
            0.65 * np.sin(2.0 * np.pi * freq * 0.9985 * t)
            + 0.25 * np.sin(2.0 * np.pi * freq * 2.001 * t)
            + 0.10 * np.sin(2.0 * np.pi * freq * 3.0 * t)
        )
        s2 = (
            0.65 * np.sin(2.0 * np.pi * freq * 1.0015 * t)
            + 0.25 * np.sin(2.0 * np.pi * freq * 1.999 * t)
            + 0.10 * np.sin(2.0 * np.pi * freq * 3.002 * t)
        )
        left[i0 : i0 + length] += s1 * fade * 0.16
        right[i0 : i0 + length] += s2 * fade * 0.16
    return np.stack([left, right], axis=1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate restrained ambient piano + cello loop bed.")
    parser.add_argument("--out", required=True, help="Output WAV path")
    parser.add_argument("--music-dir", default=None, help="Optional music folder to check for user-supplied tracks")
    parser.add_argument("--duration", type=float, default=64.0, help="Loop duration in seconds")
    parser.add_argument("--key", choices=sorted(KEY_PROGRESSIONS), default="Dm", help="Harmonic key")
    parser.add_argument("--force", action="store_true", help="Generate even if user audio exists in --music-dir")
    args = parser.parse_args()

    out_wav = Path(args.out).expanduser().resolve()
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    if args.music_dir and not args.force:
        mdir = Path(args.music_dir).expanduser().resolve()
        if mdir.exists():
            user_tracks = [
                p for p in mdir.iterdir()
                if p.is_file()
                and p.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac", ".ogg")
                and p.name != out_wav.name
            ]
            if user_tracks:
                print(f"Found user music tracks ({[p.name for p in user_tracks]}); keeping user audio.")
                return

    prog = KEY_PROGRESSIONS[args.key]
    dur_s = max(4.0, float(args.duration))
    stereo = low_cello_pad(dur_s, prog["chords"])

    note_dur = min(5.5, dur_s * 0.15)
    for onset_frac, freq, pan in prog["notes"]:
        sig = soft_felt_piano_note(freq, note_dur, amp=0.14)
        i0 = int(onset_frac * dur_s * SR)
        length = min(len(sig), stereo.shape[0] - i0)
        if length > 0:
            gl = np.sqrt(0.5 * (1.0 - pan))
            gr = np.sqrt(0.5 * (1.0 + pan))
            stereo[i0 : i0 + length, 0] += sig[:length] * gl
            stereo[i0 : i0 + length, 1] += sig[:length] * gr

    xf = min(int(1.5 * SR), stereo.shape[0] // 4)
    if xf > 0:
        w_in = np.linspace(0.0, 1.0, xf)[:, None]
        stereo[:xf] *= w_in
        stereo[-xf:] *= (1.0 - w_in)

    peak = float(np.max(np.abs(stereo)))
    if peak > 0:
        stereo = stereo / peak * 0.45

    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"GENERATED MUSIC BED ({args.key}, {dur_s:.1f}s): {out_wav}")


if __name__ == "__main__":
    main()
