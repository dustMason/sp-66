"""Extract attacks from a local stereo, 48 kHz float decode of FSTAfUqss34."""

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

RATE = 48000
PRE = 480
# Milliseconds, channel (0=L, 1=R), fit cues, independent attacks for checks.
# Cues use a common event origin across voices. The hardware is hard-panned
# except kick, which is audible on both sides with a small gain difference.
CUES = {
    "kick": (
        82,
        1,
        [133.2839809, 122.4705802, 127.7028343, 135.7269791],
        [130.1439630, 125.2617891],
    ),
    "high": (75, 0, [172.0050443, 174.7962543, 112.1794792], [215.4340703, 209.8531902]),
    "mid": (214, 1, [167.2954792, 172.8768958, 175.6685000], [207.7590417, 170.0862083]),
    "low": (283, 0, [211.9455969, 217.5283568], [209.1561066, 214.7369401]),
    "cow": (44, 0, [123.8648810, 230.4341348], [227.6444494]),
    "rim": (85, 1, [102.7613125, 105.5519583, 223.8063958], [225.2020417, 226.5964375]),
    "block": (44, 0, [239.1542624, 240.5505986], [243.3405]),
    "clave": (66, 1, [269.3283610], [270.0275979, 267.2367388]),
    "bell": (37, 1, [208.4584166, 211.2492083], [214.0391250, 216.8300208]),
    "low_bell": (37, 1, [232.8772235], [256.4235352, 259.2127466]),
    "hat": (
        108,
        0,
        [50.2036804, 52.9944262, 55.7857965, 127.8780509, 130.6673157],
        [133.4589825, 136.2501041],
    ),
    "open": (649, 0, [49.0413616, 51.8317226, 54.6217232], [50.4358502, 53.2268610, 56.0179902]),
    "snare": (
        86,
        0,
        [26.3668502, 32.1232640, 32.8203440, 33.1693864, 33.5187600, 36.3094359],
        [37.7040186, 38.4014104, 38.7501721, 39.0997572],
    ),
    "shaker": (
        108,
        1,
        [228.3422164, 261.4812949, 262.1783258, 262.8763955],
        [264.2701810, 264.9678463],
    ),
    "ride": (652, 1, [40.6692204, 43.4603561, 46.2505339], [42.0642328, 44.8554447]),
    "clap": (
        71,
        1,
        [59.5062172, 60.9015539, 113.9251375, 115.3192120, 151.5980588],
        [62.2966157, 116.7144117, 154.3894407, 155.7841090],
    ),
    "tamb": (
        110,
        0,
        [41.3662811, 42.7619567, 44.1579560, 46.9473841],
        [45.5535443, 190.6679673, 193.4581882],
    ),
    "soft": (74, 1, [122.1221637, 122.8194510, 123.5164681], [124.9128414, 125.6095150]),
}


def read(path):
    r, x = wavfile.read(path)
    if r != RATE or x.ndim != 2 or x.shape[1] != 2 or x.dtype.kind != "f":
        raise ValueError("Use a stereo 48 kHz float WAV of FSTAfUqss34")
    return x


def segment(audio, channel, cues, n):
    hits = []
    for sec in cues:
        start = RATE * sec - PRE
        p = round(start)
        hits.append(ndimage.shift(audio[p : p + n, channel].astype(float), p - start, order=5))
    return np.array(hits)


def band(y, lo, hi):
    sos = signal.butter(3, [lo, hi], fs=RATE, output="sos", btype="bandpass")
    return signal.sosfiltfilt(sos, y)


def align(x, ref, lo, hi, limit=110):
    a, b = (band(y, lo, hi)[:3000] for y in (x, ref))
    z = signal.correlate(np.pad(a, limit), b, mode="valid")
    i = z.argmax()
    if not 0 < i < len(z) - 1:
        raise ValueError("Attack outside the cue window")
    d = 0.5 * (z[i - 1] - z[i + 1]) / (z[i - 1] - 2 * z[i] + z[i + 1])
    return ndimage.shift(x, limit - i - d, order=5)


def capture(audio, name, check=False):
    ms, chan, train, test = CUES[name]
    n = PRE + 48 * ms
    sample = segment(audio, chan, test if check else train, n + 480)
    if name == "bell":
        # Remove the ride still ringing from the previous beat.
        ride = segment(audio, 1, CUES["ride"][2], 27000).mean(0)
        p = round(48000 * 1.395331 / 4)
        for i, x in enumerate(sample):
            sample[i] -= align(ride[p : p + n + 480], x, 2700, 4450, limit=155)
    if name == "low_bell" and check:
        brush = segment(audio, 1, CUES["soft"][2], n + 480).mean(0)
        sample -= np.array([align(brush, y, 4200, 9200) for y in sample])
    if name == "open":
        # Long accents are accompanied by a kick. Its isolated right channel
        # cancels the kick on the left. Use pure Disco hats for the attack.
        sample -= 0.93 * segment(audio, 1, test if check else train, n + 480)
        cues = (
            [179.1556880, 179.8525598, 167.9931982]
            if check
            else [166.5969602, 169.3878109, 172.1792139, 177.7608187, 178.4585233]
        )
        pure = segment(audio, 0, cues, PRE + 7200)
        t = np.clip((np.arange(pure.shape[1]) - PRE - 5000) / 1500, 0, 1)
        ref = pure[0]
        attacks = np.array([align(x, ref, 3500, 12200) for x in pure])
        mean = attacks.mean(0)
        for i, x in enumerate(sample):
            y = align(x, ref, 3500, 12200)
            y[: len(t)] = mean * (1 - t) + y[: len(t)] * t
            sample[i] = y
    if name == "clave" and check:
        k = segment(audio, 1, CUES["kick"][2], n + 480).mean(0)
        sample -= np.array([align(k, y, 65, 220) for y in sample])
    # Refine relative timing on narrow-band attacks, especially higher
    # frequencies where a single sample of clock jitter blurs the transient.
    lo, hi = (1100, 9400) if name not in ("kick", "high", "mid", "low") else (150, 2700)
    if name == "block" and check:
        ref = segment(audio, chan, train[:1], n + 480)[0]
    else:
        ref = sample[0]
    aligned = np.array([align(y, ref, lo, hi) for y in sample])
    floor = dict(
        low_bell=320,
        bell=430,
        cow=120,
        rim=100,
        block=175,
        clave=540,
        high=48,
        mid=72,
        hat=330,
        open=370,
        ride=134,
        shaker=520,
        soft=390,
        tamb=310,
        clap=133,
        snare=35,
    )
    y = band(aligned, floor.get(name, 20), 18500)[:, PRE:n]
    # Scale to the mono sum (L+R)/sqrt(2) used during calibration.
    y *= (1.93 if name == "kick" else 1.0) / np.sqrt(2)
    time = np.arange(y.shape[1]) / 48
    fade = 8 if ms >= 160 else 2.6
    y *= np.clip(np.minimum((time - (6 if name == "low" else 0)) / 0.18, (ms - time) / fade), 0, 1)
    return y
