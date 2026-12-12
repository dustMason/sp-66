"""Measure the firmware mixer against DavidH's 2015 Mini Pops 7 recording."""
import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.optimize import least_squares
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[1]
SHA = "4327598f28c33bab326df8eec74161b74c96d03cbc24f0f26de4a2e9a4883416"
# Downbeat seconds, seconds per quarter, offset in bars to avoid slider moves.
CUES = [
    (70.0909, .431036, 4), (91.2127, .430975, 6), (122.0282, .430913, 0),
    (153.0567, .430952, -5), (182.3628, .430992, 2), (204.7730, .430992, -4),
    (230.6286, .430862, 2), (251.3077, .430777, 4), (280.9154, .438532, 2),
    (303.5731, .430788, -3), (642.5154, .430249, 4), (619.7004, .430544, 4),
    (581.8085, .430686, 0), (542.4107, .430522, 2), (504.7306, .430720, 2),
    (461.1628, .438498, 2), (421.2323, .430612, -4), (391.9505, .430635, 4),
    (364.1104, .438498, -4), (331.1426, .430720, 5),
]
RATE = 48000
BANDS = [35, 135, 306, 515, 719, 1090, 1840, 2420, 3300, 3940, 4920,
         5700, 7700, 10800, 15000, 18000]
PTR = np.ctypeslib.ndpointer(np.float32, ndim=1, flags="C_CONTIGUOUS")


def library():
    lib = ct.CDLL(str(ROOT / "work/build/libtr66.so"))
    lib.mp7_capture.argtypes = (ct.c_uint, ct.c_uint, ct.c_uint, ct.c_float,
                                PTR, PTR, ct.c_size_t)
    lib.mp7_capture_hit.argtypes = (ct.c_uint, ct.c_uint, PTR, ct.c_size_t)
    lib.mp7_capture.restype = lib.mp7_capture_hit.restype = None
    return lib


def render(lib, mask, tempo, frames, controls, seed=3104):
    output = np.empty(frames, dtype=np.float32)
    lib.mp7_capture(mask, round(tempo * 1000), seed, float(controls[0]),
                    np.array(controls[1:], dtype=np.float32), output, frames)
    return output


def stft(x, n=3072, hop=576):
    """Hann windows of 64 ms every 12 ms."""
    windows = np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    return (np.fft.rfft(windows * np.hanning(n)) / n).astype(np.complex64)


def bands(x):
    n = (x.shape[1]-1) * 2
    ix = np.searchsorted(np.fft.rfftfreq(n, 1/RATE), BANDS)
    return np.add.reduceat(x, ix, axis=1)[:, :-1].astype(float)


def power(x):
    return bands(abs(stft(x))**2)


def settings(stems, target):
    """Estimate only controls on the physical panel, from two bars of audio."""
    scale = np.maximum(target.mean(axis=0), 0.00002)**-.22
    floor = 1e-8
    # Cross terms matter when HH, snare and tambourine share the noise source.
    i, j = np.triu_indices(len(stems))
    matrix = np.array([bands((stems[u]*stems[v].conj()).real) * (1 if u == v else 2)
                       for u, v in zip(i, j)])

    def residual(params):
        volume, *controls = params
        amp = volume * np.array([1, *controls])
        fit = np.maximum(0, np.einsum('i,ijk->jk', amp[i]*amp[j], matrix))
        return ((np.sqrt(fit + floor) - np.sqrt(target + floor)) * scale).ravel()
    return least_squares(residual, [.5]*5, bounds=(0, 1)).x


def metrics(a, b):
    # Amplitude in each time/frequency cell. Log error excludes quiet bands.
    x = np.sqrt(a)
    y = np.sqrt(b)
    cosine = (x*y).sum() / np.sqrt((a.sum() * b.sum()))
    error_db = 10 * np.log10((b.mean(0)+1e-10)/(a.mean(0)+1e-10))
    active = a.mean(0) > a.mean(0).max() * 1e-4
    high = slice(5, None)
    return dict(cosine=round(cosine, 5),
                treble_cosine=round((x[:, high]*y[:, high]).sum() /
                                    np.sqrt(a[:, high].sum()*b[:, high].sum()), 5),
                band_mae_db=round(abs(error_db[active]).mean(), 3),
                band_error_db=[round(d, 2) if ok else None for d, ok in zip(error_db, active)])


def compare(lib, path, mask, timing):
    t, dt, offset = timing
    bar = dt * lib.mp7_layer_ticks(mask) / 24
    cue = t + offset * bar
    half = round(2 * bar * RATE)
    lead = round(.032*RATE)
    raw, _ = sf.read(path, start=round((cue-.032)*44100),
                     frames=round((4*bar+.1)*44100))
    target = resample_poly(raw, 160, 147)
    # Include preceding tails and match the odd/even phase of the score.
    def trial(controls, seed=3104):
        skip = half + round(bar*RATE) * (offset % 2)
        return render(lib, mask, 60/dt, skip+half*2, controls, seed)[skip-lead:]
    core = trial(np.zeros(4))
    # Measure the actual C mix with a new noise seed after fitting the panel.
    stems = [stft(core[:half])]
    for row in np.eye(4):
        stems.append(stft((trial(row) - core)[:half]))
    panel = settings(np.array(stems), power(target[:half]))
    model = panel[0]*trial(panel[1:], 17625)
    a, b = power(target[half:half*2]), power(model[half:half*2])
    # Repeated analog hits differ even at fixed slider settings.
    repeat = metrics(a, power(target[:half]))
    return dict(start_s=round(cue, 4), bpm=round(60/dt, 3),
                master_balance_q_g_t=panel.round(4).tolist(),
                **metrics(a, b), reference_repeat_cosine=repeat["cosine"],
                reference_repeat_band_mae_db=repeat["band_mae_db"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.recording.read_bytes()).hexdigest() != SHA:
        parser.error("expected the original mono 44.1 kHz WAV from the Megaloceros archive")
    lib = library()
    names = [x.decode() for x in (ct.c_char_p * 20).in_dll(lib, "mp7_names")]
    rows = {}
    for i, name in enumerate(names):
        row = rows[name] = compare(lib, args.recording, 1 << i, CUES[i])
        print(name, row["master_balance_q_g_t"], row["cosine"], row["treble_cosine"],
              row["band_mae_db"], row["reference_repeat_cosine"])
    summary = {key: round(np.median([r[key] for r in rows.values()]), 5)
               for key in ["cosine", "treble_cosine", "band_mae_db",
                           "reference_repeat_cosine", "reference_repeat_band_mae_db"]}
    print("Median", summary)
    layer = compare(lib, args.recording, (1 << 13) | (1 << 15), (705.8382, .514125, 0))
    print("Beguine + Slow Rock", layer["cosine"], layer["band_mae_db"])
    if args.report:
        report = dict(source_sha256=SHA, band_edges_hz=BANDS, median=summary, rhythms=rows,
                      layered={"beguine+slow-rock": layer})
        args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
