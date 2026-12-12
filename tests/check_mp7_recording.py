"""Check MP-7 triggers against four bars per preset in DavidH's Korg recording."""
import argparse
import hashlib
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from compare_mp7 import CUES, SHA, library

# Name, frequency (Hz), integration window (ms), and detection threshold.
# The same threshold applies to every step in every rhythm and the layered passage.
TONES = [
    ("BD", 62, 75, .12), ("CO", 197, 75, .06), ("LB", 419, 48, .02),
    ("SB", 631, 48, .012), ("CL", 2218, 36, .025), ("RS", 1547, 16, .02),
    ("CB", 827, 55, .02),
]


def check(lib, audio, patterns, start, quarter, bars, step):
    ticks = lib.mp7_layer_ticks(patterns)
    sr = audio.samplerate
    kernels = []
    for _, hz, window, _ in TONES:
        n = int(sr * window / 1000)
        kernels.append((2 / n) * np.exp(-2j * np.pi * hz * np.arange(n) / sr))
    width = max(map(len, kernels))
    hits = rests = 0
    noise_mask = 0x1F << 10  # SD1 through HH, excluding tambourine
    noise = np.empty((bars, ticks // step))
    scheduled = np.empty_like(noise, dtype=bool)
    window = np.hanning(sr // 50)
    freq = np.fft.rfftfreq(len(window), 1 / sr)
    high = (freq >= 9000) & (freq < 14000)
    for k in range(bars * ticks):
        mask = lib.mp7_layer_events(patterns, *divmod(k, ticks))
        if k % step:
            if mask & (((1 << len(TONES)) - 1) | noise_mask):
                raise ValueError(f"unexpected off-grid hit at tick {k}")
            continue
        t = start + quarter * k / 24
        audio.seek(round(sr * t) - 100)  # allow for small onset offsets
        h = audio.read(width)
        slot = divmod(k // step, ticks // step)
        scheduled[slot] = bool(mask & noise_mask)
        spectrum = np.fft.rfft(h[100:100 + len(window)] * window)
        noise[slot] = np.linalg.norm(spectrum[high]) / len(window)
        for v, (name, _, _, threshold) in enumerate(TONES):
            kernel = kernels[v]
            amp = abs(np.dot(kernel, h[:len(kernel)]))
            hit = bool(mask & (1 << v))
            if (amp > threshold) != hit:
                raise ValueError(f"{t:.4f}s {name} amplitude {amp:.4f}, scheduled hit {hit}")
            hits += hit
            rests += not hit
    # Noise parts repeat every bar. Detect the union of their onsets.
    # CY2, the quieter cymbal, is used in Swing, March 6/8 and Latin Swing.
    threshold = .0043 if patterns & ((1 << 9) | (1 << 18) | (1 << 19)) else .0052
    detected = np.median(noise, axis=0) > threshold
    if not np.all(scheduled == detected):
        raise ValueError(f"{start}s snare / cymbal / hat rhythm mismatch")
    return hits, rests, int(detected.sum()), len(detected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.recording.read_bytes()).hexdigest() != SHA:
        parser.error("expected the original WAV linked in docs/mp7-rhythms.md")
    lib = library()
    with sf.SoundFile(args.recording) as audio:
        hits = rests = noise = slots = 0
        for p, (start, quarter, _) in enumerate(CUES):
            step = 8 if p in (8, 15, 18) else 6
            h, r, n, s = check(lib, audio, 1 << p, start, quarter, 4, step)
            hits += h
            rests += r
            noise += n
            slots += s
        print(f"20 presets matched {hits} pitched hits and {rests} rests")
        print(f"Snare / cymbal / hat matched {noise} occupied and {slots - noise} empty slots")
        h, r, n, s = check(lib, audio, (1 << 13) | (1 << 15), 705.8382, .514125, 3, 8)
        print(f"Beguine + Slow Rock matched {h} pitched hits, {r} rests and {n}/{s} noise slots")


if __name__ == "__main__":
    main()
