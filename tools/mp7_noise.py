"""Compare the MP-7 C mixer with repeated hardware hits in DavidH's recording."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.optimize import least_squares
from scipy.signal import butter, resample_poly, sosfiltfilt, welch

from compare_mp7 import SHA, library

# Source sample positions including the hardware gate delays. These address
# the original 44.1 kHz file directly. No recording is part of the firmware.
ONSETS = (
    (
        9733756, 9771718, 9885727, 9923723, 9961732, 9999719, 10037735,
        11253674, 11329653, 11405660, 11443637, 11481634, 11519613, 11557617,
        11595607, 11633617, 11671593, 16772375, 16800820, 16848295, 16876783,
        16924242, 16952724, 17000217, 17028684, 19354999, 19383483, 19430987,
        19459454, 19506951, 19535436, 19582904, 19611394, 32597403, 32835000,
        35368057, 35462671, 35620361, 35714988, 35872687, 35967317,
    ),
    (
        3642351, 3699368, 3756387, 3813430, 3870446, 3927487, 11711565,
        11750221, 11788904, 11827583, 11866271, 11904932, 11943615, 12020979,
        32937933, 32969475, 33032633, 33127291, 33158850, 33221968, 33316753,
    ),
    (
        3661341, 3718362, 3775386, 3832426, 3889451, 32906193, 33095702,
        33285034,
    ),
    (
        36041288, 36062624, 36105488, 36126782, 36169412, 36190728, 36233445,
        36254723, 36297419, 36318920, 36429360, 36445140, 36508238, 36555503,
        36571301, 36634750,
    ),
    (
        9619672, 9648196, 9657690, 9686179, 9724200, 9762201, 9876195,
        9914200, 19345497, 19421465, 19497424, 19573397, 35336557, 35494137,
        35588872, 35651891, 35841198, 35904217,
    ),
    (
        1201849, 1210766, 1219699, 1228656, 1255426, 1273302, 1282230,
        1291161, 1300090, 1317939, 1326721, 1335819, 1344720, 1603666,
        1612606, 1621539, 1630476, 1639410, 1648322, 1657242, 1666158,
        1675109, 1684031, 1692965, 1701904, 1710838, 1719746, 1728672,
        1737589, 2551114, 2572494, 2593878, 2615250, 2636620, 2657963,
        2679354, 2700711,
    ),
    (
        19654018, 19666908, 19686257, 19705583, 19724947, 19744254, 19763595,
        19782925, 19802298, 19821606, 19840938, 21117196, 21136512, 21155850,
        21194563, 21213857, 21233194, 21239653, 21271911, 21291210, 21310565,
        21349259, 21368554, 21387901, 21426615, 21445924, 21465273, 21484594,
        21503959, 21523271, 21542609, 21561938,
    ),
    (21650902, 21726868, 21802854, 21878796, 21954760, 22030741, 22106712),
)

SD1, SD2, CY1, CY2, HH, TAM, ACCENT = [1 << i for i in (10, 11, 12, 13, 14, 15, 18)]
VOICES = (
    # Trigger, label, clean window (ms), high-pass cutoff to exclude kick.
    (SD1 | HH, "SD1+HH", 202, 0),
    (SD2, "SD2", 310, 0),
    (CY1, "CY1", 400, 1000),
    (CY2, "CY2", 190, 1000),
    (HH, "HH", 68, 1000),
    (TAM, "TAM", 145, 1000),
    (HH | ACCENT, "HH+", 68, 1000),
    (CY1 | HH, "CY1+HH", 400, 1000),
)


def metrics(y, cutoff):
    """Ensemble mean power in time and frequency, with no per-hit leveling."""
    if cutoff:
        y = sosfiltfilt(butter(3, cutoff, "high", fs=44100, output="sos"), y)
    energy = np.mean(y**2, axis=0)
    t50, t90 = np.searchsorted(energy.cumsum() / energy.sum(), [.5, .9]) / 44.1
    fft = np.mean(abs(np.fft.rfft(y, 44100))**2, axis=0)
    fft[[0, -1]] *= .5
    centroid = np.sum(np.arange(len(fft)) * fft) / fft.sum()
    bands = np.round(40 * 2**(np.arange(28) / 3)).astype(int)
    spectrum = np.add.reduceat(fft, bands)[:-1]
    # Short bins around the onset and wider bins toward the tail.
    edges = np.r_[0, np.round(44.1 * 2.0**(np.arange(-4, 19) / 2))].astype(int)
    envelope = np.add.reduceat(energy, edges[edges < len(energy)])
    return energy.sum(), t50, t90, centroid, spectrum, envelope


def error(a, b):
    # Exclude bins below 0.1% of reference energy in both signals.
    mask = np.maximum(a, b) >= a.sum() * .001
    return np.mean(np.abs(10*np.log10((b[mask]+1e-20) / (a[mask]+1e-20))))


def extract(wav, index):
    frames = round(44.1 * VOICES[index][2])
    reference = []
    for start in ONSETS[index]:
        wav.seek(start)
        reference.append(wav.read(frames))
    return np.array(reference)


def compare(lib, reference, index):
    mask, name, ms, cutoff = VOICES[index]
    frames = reference.shape[1]
    audio = np.empty((128, 48*ms), np.float32)
    for seed, dst in enumerate(audio, 1):
        lib.mp7_capture_hit(mask, seed * 2654435761, dst, len(dst))
    # The machine's measured kick peak is 0.505 at this recording level.
    audio = resample_poly(audio, 147, 160, axis=1)[:, :frames] * .505
    a = metrics(reference, cutoff)
    b = metrics(audio.astype(np.float64), cutoff)
    level = 10*np.log10(b[0]/a[0])
    spec = error(a[4], b[4])
    env = error(a[5], b[5])
    print(f"{name:6} {len(reference):2} {level:+.2f}  {spec:.2f}  {env:.2f}"
          f"   {a[1]:5.2f}/{b[1]:5.2f}  {a[2]:6.2f}/{b[2]:6.2f}  {a[3]:5.0f}/{b[3]:5.0f}")
    return abs(level) < .7 and spec < 1 and env < 1 and abs(b[2]/a[2]-1) < .09


def fit_snare(x):
    """Solve both pulse responses together with shared frequencies and decays."""
    t = np.arange(len(x[0])) / 44.1
    guess = (.05, .16, 2800, .45, 50, 5, 40)
    lower = (.01, .05, 1300, .20, 40, 2, 15)
    upper = (.20, .50, 4400, 1.5, 300, 12, 80)

    def solve(params, final=False):
        pole = np.exp(-t/params[0])
        cols = []
        for tau, hz in params[1:].reshape(3, 2):
            osc = np.exp(t * (-1/tau + 2j*np.pi*.001*hz))
            cols.extend((osc.real-pole, osc.imag))
        basis = np.array(cols).T
        weights = np.linalg.lstsq(basis, x.T, rcond=None)[0]
        model = np.einsum("ij,jk->ki", basis, weights)
        if final:
            print("Snare return pole ms", params[0])
            for i, (tau, hz) in enumerate(params[1:].reshape(3, 2)):
                print(f"{hz:.2f} Hz {tau:.4f} ms, SD1/2 cos", weights[i*2],
                      "sin", weights[i*2+1])
            return model
        return ((x-model) * [[1], [2]]).ravel()

    solution = least_squares(solve, guess, bounds=(lower, upper), x_scale=guess)
    return solve(solution.x, True)


def fit_band(y, index):
    """Fit a locally stationary resonator to an ensemble at the 48 kHz design rate."""
    f, power = welch(y, fs=44100, nperseg=min(y.shape[1], 1100), nfft=4410)
    power = power.mean(axis=0)
    valid = (f >= (1500 if index >= 2 else 400)) & (f <= 19800)
    target = power[valid] * 24000
    z = np.exp(-2j*np.pi*f[valid]/48000)
    p = (.245, .28, .225, .225, .344, -.09, .344)[index]
    k = (0, 0, -.052, -.018, -.025, -.32, -.025)[index]
    numerator = (1-z) * (1+p*z+k*z*z)
    weight = (target/target.mean())**.25

    def residual(params):
        hz, q, gain = params
        w = 2*np.pi*hz/48000
        d = np.sin(w)/(2*q)
        a1, a2 = 2*np.cos(w)/(1+d), (d-1)/(1+d)
        model = gain * numerator / (1-a1*z-a2*z*z)
        return weight*np.log(abs(model)**2 / target)

    guess = (4500, 20 if index == 5 else 1, np.std(y))
    result = least_squares(residual, guess, bounds=((1000, .3, 1e-6), (15000, 150, 1)))
    print(f"{result.x[0]:5.0f} Hz  Q {result.x[1]:5.2f}  RMS {np.std(y):.5f}")


def fit(hits):
    # SD1 has simultaneous HH. Use the clean windows before and after it.
    windows = (
        ((.5, 2.8), (45, 60), (75, 160)),
        ((.5, 12), (22, 54), (72, 112), (135, 210)),
        ((2, 170),), ((2, 140),), ((4, 11), (12, 27)),
        ((5, 15), (16, 32), (34, 55), (60, 95)), ((4, 27),),
    )
    pulse = fit_snare(np.array([a[:, :840].mean(axis=0) for a in hits[:2]]))
    for i, y in enumerate(hits[:len(windows)]):
        if i < 2:
            y = y.copy()
            y[:, :840] -= pulse[i]
        else:
            y = sosfiltfilt(butter(3, 1000, "high", fs=44100, output="sos"), y)
        for lo, hi in windows[i]:
            print(f"{VOICES[i][1]:6} {lo:3}-{hi:<3} ms", end="  ")
            fit_band(y[:, round(lo*44.1):round(hi*44.1)], i)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("--fit", action="store_true", help="refit snare pulses and selected filter bands")
    args = parser.parse_args()
    if hashlib.sha256(args.wav.read_bytes()).hexdigest() != SHA:
        parser.error("expected the original Korg Mini Pops 7.wav")
    lib = library()
    print("Voice   N dE dB  spec   env     t50 ms       t90 ms      centroid Hz (real/C)")
    with sf.SoundFile(args.wav) as wav:
        hits = [extract(wav, i) for i in range(len(VOICES))]
    ok = [compare(lib, h, i) for i, h in enumerate(hits)]
    if args.fit:
        fit(hits)
    if not all(ok):
        raise SystemExit("Noise calibration outside tolerance")


if __name__ == "__main__":
    main()
