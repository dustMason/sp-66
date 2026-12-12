"""Check the C resonators against DavidH's recording. --fit also prints modal fits."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
from scipy import ndimage, optimize, signal
import soundfile as sf

from compare_mp7 import CUES, RATE, SHA, library, render as render_pattern

FS = 44100
NAMES = ['kick', 'conga', 'large bongo', 'small bongo', 'clave', 'rim',
         'cowbell', 'quijada', 'guiro', 'guiro short']


def lowpass(x, hz):
    return signal.sosfiltfilt(signal.butter(5, hz, fs=FS, output='sos'), x)


def median_hit(read, times, frames, threshold=-.016, cutoff=None):
    """Align repeated negative-going attacks and suppress unrelated voices."""
    hits = []
    for t in times:
        x = read(t - .006, frames + 617)
        x -= np.median(x[:90])
        ix = np.flatnonzero(x[:528] < threshold)
        if not len(ix) or ix[0] < 25:
            continue
        i = ix[0] - 1
        y = x[i-22:i+frames+30]
        if hits:
            r = np.correlate(y[:222], hits[0][10:210])
            k = r.argmax()
            if abs(k - 10) > 6:
                continue
            d = k - 10 + .5*(r[k-1]-r[k+1]) / (r[k-1]+r[k+1]-2*r[k])
            y = ndimage.shift(y, -d, order=5)
        hits.append(y)
    m = np.median(hits, axis=0)
    if cutoff:
        # Keep the excitation broadband. Reject concurrent hat/noise in the tail.
        blend = np.clip((np.arange(len(m)) - 85)/40, 0, 1)
        m += blend * (lowpass(m, cutoff) - m)
    return m[22:22+frames]


def samba(beat, count=5):
    return 91.2127 + .430975 * (beat + 4*np.arange(count))


def rumba(beat, parity):
    return 153.0567 + .430952*beat - 1.724*np.arange(parity, 6, 2)


def merengue():
    return 619.7004 + .430544 * (3 + 4*np.arange(8))


def calibration(read):
    cow = median_hit(read, np.r_[samba(1), samba(2.5)], 7800, -.04)
    both = median_hit(read, np.r_[samba(0), samba(2)], 7800, -.04)
    kick = lowpass(np.pad(both - .958*cow, (200, 0)), 630)[200:]
    conga = median_hit(read, merengue()[:6], 18100, cutoff=420)
    times = np.r_[rumba(1, 0)[0], 153.0567 + .430952*2.5 - 1.724*np.arange(1, 6)]
    high = median_hit(read, times, 1800, cutoff=2600)
    low = median_hit(read, rumba(1.5, 1), 3000, cutoff=1800)
    clave = median_hit(read, rumba(1.5, 0), 3000, cutoff=3900) - low
    rim = median_hit(read, np.arange(445.8157, 454.8, .877), 260, -.13)
    return [kick, conga, low, high, clave, rim, cow]


def held_out(read):
    yield (0,), lowpass(read(89.4869, 8820), 700)[88:]
    yield (1,), median_hit(read, np.r_[samba(3, 6), merengue()[6:]], 18100, cutoff=420)
    yield (0, 2), median_hit(read, np.r_[rumba(0, 1), rumba(2, 0)], 7200, cutoff=1800)
    yield (3, 4), median_hit(read, rumba(1, 1), 1600, -.14, 3550)
    yield (5,), median_hit(read, np.arange(480.019, 487, .877), 260, -.2)
    cow = median_hit(read, [90.5662375], 4400, -.05)
    blend = np.clip((np.arange(len(cow)) - 350)/200, 0, 1)
    yield (6,), cow + blend * (lowpass(cow, 1300) - cow)


def fit(x, guess, ridge):
    """Variable projection. Fit two amplitudes linearly per frequency and decay."""
    seconds = np.arange(len(x))/FS
    penalty = ridge * np.sqrt(len(x)) * np.eye(len(guess))
    target = np.r_[x, np.zeros(len(guess))]
    target[0] = 0

    def solve(params, final=False):
        columns = []
        for hz, tau in params.reshape(-1, 2):
            z = np.exp(seconds * (2j*np.pi*hz - 1000/tau))
            columns.extend((z.real, z.imag))
        matrix = np.vstack([np.array(columns).T, penalty])
        matrix[0] *= 40  # Start near zero to avoid spurious clicks.
        a = np.linalg.lstsq(matrix, target, rcond=None)[0]
        y = np.sum(matrix*a, axis=1)
        if final:
            return a / abs(y[1:len(x)]).max()
        return y - target

    low = [20, .005] * (len(guess)//2)
    high = np.minimum([12500, 200] * (len(guess)//2), 9*np.array(guess))
    p = optimize.least_squares(solve, guess, bounds=(low, high),
                               x_scale=guess, max_nfev=90).x
    a = solve(p, final=True)
    for row in np.column_stack((p.reshape(-1, 2), a.reshape(-1, 2))):
        print("    { %.2ff, %.4ff, %.5ff, %.5ff }," % tuple(row))


def refit(read, hits):
    guesses = [[62, 33, 31, 13, 60, 10, 75, 2.4], [195, 90, 195, 25, 600, .2],
               [422, 16, 413, 3, 700, .12], [630, 10, 640, 1.5, 520, .1],
               [2225, 6, 2200, 1, 700, .12], [1625, .7, 1100, .38, 7300, .03],
               [834, 32, 830, 10, 4950, 2.5, 1900, .12]]
    for name, x, guess in zip(NAMES, hits, guesses):
        print(name)
        fit(x, guess, .005 if name == 'rim' else .0008)
    guiro = [4180, .22, 1950, .11, 12000, .027]
    for name, t, guess in [
        ('QUI_ATTACK', 2.144263, [2520, .8, 2330, .52, 900, .12]),
        ('QUI_SECOND', 2.162199, [2650, .8, 2400, .54, 1530, .12]),
        ('QUI_RING', 2.198617, [2750, .52, 1100, .13, 5000, .04]),
        ('GUI_ATTACK', 42.291111, guiro), ('GUI_RING', 42.356372, guiro),
    ]:
        print(name)
        fit(read(t, 264), guess, .0025)


def measure(x, y):
    """Allow a single fractional delay of at most nine samples, no time warp."""
    y = np.pad(y[:len(x)], (24, 0))
    x = np.pad(x, (24, 0))
    lag = np.argmax(np.correlate(np.pad(x, (8, 8)), y)) - 8
    best = optimize.minimize_scalar(lambda d: -np.corrcoef(x, ndimage.shift(y, d))[0, 1],
                                    bounds=(lag-1, lag+1), method='bounded')
    level = 10*np.log10(np.dot(y, y) / np.dot(x, x))
    return -best.fun, level, best.x*1000/FS


def report(name, x, y):
    rho, db, _ = measure(x, y)
    print(f'{name:22} r={rho:.5f}  rms error={db:+.2f} dB')


def conga_pairs(read, lib):
    """Compare level changes across repeated conga strikes in four bars."""
    print('Conga pairs, second / first RMS ratio')
    for index, name in [(2, 'Mambo'), (3, 'Rumba'), (12, 'Cha Cha'),
                        (13, 'Beguine'), (19, 'Latin Swing')]:
        start, beat, bar_offset = CUES[index]
        x = read(start + beat*4*bar_offset, round(17*beat*FS))
        y = render_pattern(lib, 1 << index, 60/beat, round(17*beat*RATE), [0]*4)
        gap = .75 if index == 19 else .5

        def ratio(wave, rate):
            band = signal.butter(4, [160, 240], fs=rate, btype='bandpass', output='sos')
            wave = signal.sosfiltfilt(band, wave)

            def level(t):
                window = wave[round((t+.018)*rate):round((t+.15)*rate)]
                return np.linalg.norm(window)

            return np.mean([level((b+gap)*beat)/level(b*beat) for b in (3, 7, 11, 15)])

        a, b = ratio(x, FS), ratio(y, RATE)
        print(f'{name:22} recording={a:.3f}  C={b:.3f}  error={20*np.log10(b/a):+.2f} dB')


def compare(path, run_fit):
    lib = library()

    def render(*voices):
        y = np.zeros(RATE, dtype=np.float32)
        lib.mp7_capture_hit(sum(1 << v for v in voices), 1, y, len(y))
        return signal.resample_poly(y*.505, 147, 160)

    with sf.SoundFile(path) as wav:
        def read(t, n):
            wav.seek(round(FS*t))
            return wav.read(n)

        hits = calibration(read)
        print('Calibration')
        for k, x in enumerate(hits):
            report(NAMES[k], x, render(k))
        for k, t, ms in [(7, 2.143129, 370), (8, 42.291111, 320), (9, 42.042951, 56)]:
            x = read(t, round(ms*FS/1000))
            y = render(k)[:len(x)]
            report(NAMES[k], x, y)
            spectrum = abs(np.fft.rfft([x, y], FS))
            a, b = np.sqrt(np.add.reduceat(spectrum**2, np.arange(0, FS//2, 20), axis=1))
            cosine = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
            print(f'  spectrum cosine in 20 Hz bands={cosine:.5f}')
            peaks, _ = signal.find_peaks(abs(signal.hilbert(y)), height=.018, distance=.003*FS)
            windows = [slice(max(0, p-37), p+220) for p in peaks]
            rho, _, lag = np.array([measure(x[w], y[w]) for w in windows]).T
            print(f'  {len(rho)} pulses, median r={np.median(rho):.5f}, '
                  f'median |delay|={np.median(abs(lag)):.3f} ms')
        print('Separate strikes')
        for voices, x in held_out(read):
            report(' + '.join(NAMES[k] for k in voices), x, render(*voices))
        print('Separate pulses')
        for voice, label, t, start in [
            (7, 'first knock', 5.38463, .001134),
            (7, 'second knock', 5.40970, .01907),
            (7, 'later knock', 5.44606, .05549),
            (8, 'first tooth', 44.40431, 0),
            (8, 'later tooth', 16.48883, .01323),
        ]:
            x = read(t-.0003, 264)
            y = np.pad(render(voice), (13, 0))[int(start*FS):]
            report(label, x, y)
        conga_pairs(read, lib)
        if run_fit:
            refit(read, hits)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recording', type=Path)
    parser.add_argument('--fit', action='store_true')
    args = parser.parse_args()
    if hashlib.sha256(args.recording.read_bytes()).hexdigest() != SHA:
        parser.error('unexpected recording, see docs/mp7-tone.md')
    compare(args.recording, args.fit)
