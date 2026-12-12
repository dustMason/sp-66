"""Check the C sequencer and mix against Elka Drumstar 64 recordings."""

import argparse
import ctypes as ct
import json
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

from compare_mp7 import metrics, power, BANDS, ROOT, RATE, PTR
from ds64_refs import read, capture, segment, PRE

# Half-bar boundaries in FSTAfUqss34. Start inclusive, end exclusive,
# family and variation as numbered on the panel. Omit selector changes.
START = 12.7618
WINDOW = 1.395331
CUES = [
    (0, 8, 1, 2),
    (8, 12, 2, 2),
    (13, 19, 3, 2),
    (20, 25, 4, 2),
    (26, 32, 5, 2),
    (33, 36, 6, 2),
    (36, 40, 7, 2),
    (40, 44, 7, 1),
    (44, 48, 7, 3),
    (48, 52, 7, 4),
    (52, 55, 8, 4),
    (56, 60, 8, 1),
    (60, 64, 8, 2),
    (64, 67, 8, 3),
    (68, 72, 8, 4),
    (72, 78, 9, 4),
    (78, 81, 9, 3),
    (82, 90, 9, 1),
    (94, 98, 10, 1),
    (98, 102, 10, 2),
    (102, 105, 10, 3),
    (106, 109, 10, 4),
    (110, 114, 11, 4),
    (114, 118, 11, 3),
    (118, 122, 11, 1),
    (122, 126, 11, 2),
    (126, 130, 12, 2),
    (130, 133, 12, 3),
    (134, 136, 12, 1),
    (136, 139, 13, 1),
    (140, 147, 13, 4),
    (148, 151, 14, 4),
    (152, 153, 14, 3),
    (154, 157, 14, 1),
    (159, 161, 15, 2),
    (162, 165, 15, 3),
    (166, 170, 15, 4),
    (170, 173, 16, 4),
    (174, 177, 16, 3),
    (178, 181, 16, 1),
    (182, 185, 16, 2),
]


# In enum Ds64Voice order. "soft" is the brush-like second shaker.
VOICES = (
    "kick high mid low cow rim block hat open snare shaker ride clap clave "
    "tamb tom bell soft low_bell"
).split()
# Segments with steady tempo in FAuJajkJLVc. Seconds and bar lengths.
GROUPS = {
    "funk": (7.8062, 1.99977),
    "16-beat": (64.625, 1.99977),
    "disco": (115.172, 1.99975),
    "latin": (192.274, 2.18155),
    "samba": (246.2055, 1.99977),
    "slow-rock": (285.116, 2.18155),
    "slow-rock-fast": (299.390, 1.99977),
}
# Segment, recorded bar (intro = 0), preset id, C playback bar and action.
# The intro is separate from the phrase, so the first normal bar is index 0.
MONO_CUES = [
    ("funk", 0, 32, 0, "intro"),
    ("slow-rock", 0, 24, 0, "intro"),
    ("funk", 4, 32, 1, "fill"),
    ("16-beat", 4, 36, 1, "fill-a"),
    ("16-beat", 13, 37, 2, "fill-b"),
    ("disco", 16, 40, 1, "fill-a"),
    ("disco", 21, 41, 2, "fill-b"),
    ("latin", 4, 55, 1, "fill"),
    ("samba", 8, 61, 1, "fill"),
    ("slow-rock-fast", 6, 26, 1, "fill"),
    ("funk", 2, 32, 1, "score"),
    ("funk", 6, 33, 0, "score"),
    ("16-beat", 2, 36, 1, "score"),
    ("disco", 2, 40, 1, "score"),
    ("latin", 10, 53, 1, "score"),
    ("samba", 2, 60, 1, "score"),
    ("slow-rock", 1, 24, 0, "score"),
]
# Use one set of levels for the entire second recording. The knob and
# slider actually move. No per-pattern optimization in the check.
MONO_BALANCE = 0.40
MONO_GAIN = 0.67
KEYS = ("cosine", "treble_cosine", "band_mae_db")


def library():
    lib = ct.CDLL(str(ROOT / "work/build/libtr66.so"))
    lib.ds64_capture_pair.argtypes = [
        ct.c_uint,
        ct.c_uint,
        ct.c_float,
        ct.c_int,
        PTR,
        PTR,
        ct.c_size_t,
    ]
    lib.ds64_capture_hit.argtypes = [ct.c_uint32, PTR, ct.c_size_t]
    lib.ds64_capture_pair.restype = lib.ds64_capture_hit.restype = None
    return lib


def hit(lib, mask, frames=RATE):
    out = np.empty(frames, np.float32)
    lib.ds64_capture_hit(mask, out, len(out))
    return out


def render(lib, pattern, half_bar, phase, n, *, balance=0.5, fill=-1):
    """Run the actual C clock, including any hits before the comparison."""
    tempo = round(120000 / half_bar)
    skip = round(phase * RATE * 120000 / tempo)
    mid, side = np.empty((2, skip + n), np.float32)
    lib.ds64_capture_pair(pattern, tempo, balance, fill, mid, side, skip + n)
    a, b = mid[skip:], side[skip:]
    # Remove the instrument trim. The internal sum is (L+R)/sqrt(2).
    return np.array([a + b, a - b]) / (2.5 * np.sqrt(2))


def median(rows):
    return {k: round(float(np.median([z[k] for z in rows])), 5) for k in KEYS}


def compare_mix(lib, names, audio):
    rows = []

    def stereo(x):
        return np.vstack((power(x[0]), power(x[1])))

    def mono(x):
        return power(x.sum(0) / np.sqrt(2))

    for first, end, family, variation in CUES:
        pattern = 4 * (family - 1) + variation - 1
        n = round(RATE * (end - first) * WINDOW)
        start = round(RATE * (START + first * WINDOW + 0.0009))
        phase = first % 8
        model = render(lib, pattern, WINDOW, phase + 8, n)
        ref = audio[start : start + n].T
        rows.append(
            dict(
                pattern=names[pattern],
                start_s=round(start / RATE, 4),
                half_bars=end - first,
                phase=phase,
                stereo=metrics(stereo(ref), stereo(model)),
                mono=metrics(mono(ref), mono(model)),
            )
        )
    return dict(
        source="FSTAfUqss34",
        bpm=round(120 / WINDOW, 3),
        balance=0.5,
        presets=len(set(q["pattern"] for q in rows)),
        spans=rows,
        median_stereo=median([q["stereo"] for q in rows]),
        median_mono=median([q["mono"] for q in rows]),
    )


def attacks_power(attacks):
    # Include the start and end of isolated sounds shorter than the FFT window.
    return np.mean([power(np.pad(y, 1640)) for y in attacks], axis=0)


def compare_hit(model, attacks):
    target = attacks.mean(0)
    similarity = signal.correlate(np.pad(target, 120), model, mode="valid").max()
    result = metrics(attacks_power(attacks), attacks_power([model]))
    result.update(
        hits=len(attacks),
        waveform_correlation=round(
            similarity / (np.linalg.norm(target) * np.linalg.norm(model)), 5
        ),
    )
    return result


def compare_hits(lib, audio):
    rows = {}
    for j, name in enumerate(VOICES):
        if name == "tom":
            continue
        attacks = capture(audio, name, check=True)
        q = compare_hit(hit(lib, 1 << j, attacks.shape[1]), attacks)
        repeat = metrics(attacks_power(attacks), attacks_power(capture(audio, name)))
        q.update(repeat_cosine=repeat["cosine"], repeat_mae_db=repeat["band_mae_db"])
        rows["brush" if name == "soft" else name] = q
    return dict(voices=rows, median=median(rows.values()))


def compare_fills(lib, names, path):
    rate, audio = wavfile.read(path)
    if rate != RATE or audio.ndim != 1 or audio.dtype.kind != "f":
        raise ValueError("Use a mono 48 kHz float WAV of FAuJajkJLVc")
    rows = []
    for group, index, pattern, bar, action in MONO_CUES:
        t, dt = GROUPS[group]
        n = round(dt * RATE)
        start = round((t + dt * index + 0.0008) * RATE)
        offset = bar * 2 + (8 if action == "score" else 0)
        pair = render(
            lib,
            pattern,
            dt / 2,
            offset,
            n,
            balance=MONO_BALANCE,
            fill=-1 if action == "score" else bar,
        )
        ref = audio[start : start + n]
        synth = pair.sum(axis=0) * (MONO_GAIN / np.sqrt(2))
        rows.append(
            dict(
                pattern=names[pattern],
                action=action,
                start_s=round(start / RATE, 4),
                **metrics(power(np.pad(ref, 1536)), power(np.pad(synth, 1536)))
            )
        )
    # Four upper tom strokes in Funk with no other drum until 125 ms.
    # The second recording has reversed polarity. Keep its fixed gain.
    times = [17.18165, 25.18008, 41.17865, 57.17667]
    n = round(0.118 * RATE)
    attacks = segment(-audio[:, None], 0, times, PRE + n)[:, PRE:]
    tom = hit(lib, 1 << VOICES.index("tom"), n) * MONO_GAIN
    return dict(
        source="FAuJajkJLVc",
        balance=MONO_BALANCE,
        gain=MONO_GAIN,
        spans=rows,
        median=median(rows),
        fill_tom=compare_hit(tom, attacks),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stereo", type=Path, help="FSTAfUqss34, decoded to 48 kHz stereo float WAV")
    p.add_argument("--fills", type=Path, help="FAuJajkJLVc, decoded to 48 kHz mono float WAV")
    p.add_argument("--report", type=Path)
    args = p.parse_args()
    lib = library()
    names = [n.decode() for n in (ct.c_char_p * 64).in_dll(lib, "ds64_names")]
    audio = read(args.stereo)
    mixes = compare_mix(lib, names, audio)
    attacks = compare_hits(lib, audio)
    report = dict(band_edges_hz=BANDS, mixes=mixes, attacks=attacks)
    print("Stereo", mixes["median_stereo"])
    print("Mono", mixes["median_mono"])
    print("Separate attacks", attacks["median"])
    if args.fills:
        report["second_recording"] = compare_fills(lib, names, args.fills)
        print("Second recording", report["second_recording"]["median"])
    if args.report:
        args.report.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
