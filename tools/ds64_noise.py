"""Fit resonances and shaped noise to the Elka Drumstar 64 percussion."""

from pathlib import Path
import argparse

import numpy as np
import scipy.optimize as so
from scipy.fft import rfft

from ds64_refs import RATE, capture, read

VOICES = ["hat", "open", "snare", "shaker", "ride", "clap", "tamb", "soft"]


def shapes(name):
    snare = [
        (0, 0),
        (0.55, 0),
        (2, 0.55),
        (6, 0.89),
        (13, 1),
        (27, 0.80),
        (41, 0.57),
        (66, 0.26),
        (76, 0.12),
        (84, 0),
    ]
    stick = [(0, 0), (0.7, 0.4), (1, 1), (2, 0.5), (4, 0.2), (9, 0)]
    onset = [(0, 0), (0.35, 0), (1, 0.5), (3, 1), (6, 0.8), (14, 0.28), (20, 0)]
    long = [
        (0, 0),
        (2, 0.4),
        (6, 0.75),
        (24, 1),
        (107, 0.93),
        (176, 0.75),
        (280, 0.52),
        (455, 0.3),
        (610, 0.17),
        (642, 0),
    ]
    bell = [(0, 0), (8, 0.4), (80, 1), (165, 0.94), (279, 0.35), (341, 0)]
    early = [(0, 0), (5, 1), (40, 0.9), (98, 0.28), (133, 0)]
    defs = {
        "snare": [snare, onset],
        "clap": [
            [
                (0, 0),
                (0.45, 0.05),
                (3, 0.62),
                (11, 0.56),
                (16, 0.51),
                (20, 1),
                (26, 0.8),
                (35, 0.45),
                (48, 0.6),
                (63, 0.20),
                (68, 0),
            ],
            onset,
        ],
        "soft": [[(0, 0), (9, 0.15), (18, 0.85), (35, 1), (55, 0.82), (67, 0)]],
        "shaker": [
            [
                (0, 0),
                (8, 0.12),
                (16, 0.74),
                (22, 1),
                (37, 1),
                (48, 0.6),
                (62, 0.54),
                (74, 0.19),
                (92, 0),
            ]
        ],
        "tamb": [
            [(0, 0), (9, 0.21), (20, 0.89), (45, 1), (59, 0.8), (72, 0.49), (100, 0.07), (109, 0)]
        ],
        "hat": [
            [
                (0, 0),
                (0.4, 0.3),
                (1, 1),
                (5, 1),
                (9, 0.57),
                (15, 0.34),
                (24, 0.29),
                (40, 0.102),
                (61, 0.03),
                (97, 0),
            ],
            onset,
        ],
        "open": [long, onset, [(0, 0), (1, 0.09), (3.1, 1), (4.2, 0.4), (5.8, 0)], early, bell],
        "ride": [
            [
                (0, 0),
                (2, 1),
                (70, 0.86),
                (103, 0.73),
                (160, 0.52),
                (256, 0.31),
                (430, 0.12),
                (605, 0.08),
                (643, 0),
            ],
            stick,
            early,
            bell,
        ],
    }
    return defs[name]


def env(seq, n):
    return np.interp(np.arange(n) * (1 / 48), *zip(*seq))


def basis(f, e, t):
    a = 2 * np.pi * f * t
    w = np.array([np.sin(a) * e, np.cos(a) * e])
    return w


def search(name, X):
    """Matching pursuit over a small set of amplitude envelopes and a free frequency."""

    n = len(X)
    fhi = 16200
    flo = 60 if name == "snare" else 230
    strengths = shapes(name)
    E = np.array([env(seq, n) for seq in strengths])
    t = np.arange(n) / 48000
    b = X.copy()
    osc = []
    maxmode = {
        "snare": 95,
        "clap": 96,
        "soft": 62,
        "shaker": 76,
        "hat": 82,
        "open": 74,
        "ride": 75,
        "tamb": 75,
    }[name]
    norm = np.linalg.norm(E, axis=1)[:, None]

    def makeosc(k, f, steps):
        nonlocal b
        n1 = min(n, int(strengths[k][-1][0] * 48))
        a = E[k, :n1]
        w = t[:n1]
        y = b[:n1]

        def solve(p):
            U = basis(p, a, w)
            m = np.einsum("ij,kj->ik", U, U)
            v = np.einsum("ij,j->i", U, y)
            z = np.linalg.solve(m, v)
            return -sum(z * v)

        d = 6000 / n1
        f = so.minimize_scalar(
            solve, bounds=(f - d * steps, f + d * steps), method="bounded", options={"xatol": 0.01}
        ).x
        U = basis(f, a, w)
        m = np.einsum("ij,kj->ik", U, U)
        v = np.einsum("ij,j->i", U, y)
        z = np.linalg.solve(m, v)
        yy = np.einsum("i,ij->j", z, U)
        b[:n1] -= yy
        return k, f, *z, yy

    def update(indices):
        for k in indices:
            i, f, _, _, z = osc[k]
            b[: len(z)] += z
            osc[k] = makeosc(i, f, 2)

    for j in range(maxmode):
        nfft = 2 ** int(np.ceil(np.log2(n * 4)))
        F = np.fft.rfftfreq(nfft, 1 / 48000)
        L = np.abs(rfft(E * b, n=nfft, axis=1)) / norm
        # penalize over-fitting very small regions
        if name in ["ride", "open"]:
            L[1:] *= 0.92 if j < 22 else 0.82
        for k in range(len(E)):
            L[k, : round(max(flo, 800 / strengths[k][-1][0]) / 48000 * nfft)] = 0
        L[:, round(fhi / 48000 * nfft) :] = 0
        i, k = np.unravel_index(np.argmax(L), L.shape)
        f = F[k]
        osc.append(makeosc(i, f, 1.5))
        if j + 1 in (4, 12, 24, 36, 50, 66, 84, maxmode):
            update(range(len(osc)))
    for _ in range(4):
        update(range(len(osc)))
    return np.array([o[:4] for o in osc]), b


def band_power(y, width=500):
    n = len(y)
    f = np.fft.rfftfreq(n, 1 / RATE)
    groups = (f / width).astype(int)
    w = abs(rfft(y)) ** 2
    return np.bincount(groups, weights=w) * 2 / n


def noise(name, res, seed, variation):
    # The residual is replaced by white noise passed through a smooth,
    # symmetric FIR. Follow changes in RMS with a coarse envelope.
    n = len(res)
    long = name in ("open", "ride")
    ms = [0, 1, 3, 6, 9, 13, 18, 23, 29, 35, 41, 48, 55, 62, 69, 76, 85, 96]
    if long:
        ms += [109, 134, 162, 195, 240, 300, 390, 490, 580, 615, 630]
    frames = np.array([t * 48 for t in ms if t * 48 < n - 100] + [n - 1])
    amps = np.zeros(len(frames))
    for i in range(1, len(amps) - 1):
        section = res[(frames[i - 1] + frames[i]) // 2 : (frames[i] + frames[i + 1]) // 2]
        variation_section = variation[
            :, (frames[i - 1] + frames[i]) // 2 : (frames[i] + frames[i + 1]) // 2
        ]
        amps[i] = np.sqrt(np.mean(section**2) + np.mean(variation_section**2))
    gains = np.interp(np.arange(n), frames, amps)
    # Uniform LCG, identical to the one in tools/ds64_bank_noise.c.
    z = []
    for _ in range(n):
        seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
        z.append(((seed >> 8) / 8388608) - 1)
    z = np.pad(z, (24, 0))
    atoms = [z[j : j + n] + z[24 - j : 24 - j + n] for j in range(12)] + [z[12 : 12 + n]]
    atoms = np.array(atoms)
    basis = atoms * gains
    # Averaging repeated attacks loses some of the upper-frequency energy.
    # Restore their variance as filtered noise alongside the modal residual.
    P = band_power(res) + np.mean([band_power(v) for v in variation], axis=0)
    scale = np.sqrt(P.max())

    def err(w):
        return (np.sqrt(band_power(np.einsum("i,ij->j", w, basis))) - np.sqrt(P)) / scale

    fir = so.least_squares(err, [0.0] * 12 + [1.0]).x
    return frames, amps, fir, atoms


def spectrum(n, win):
    """Band energies for overlapping Hann windows and their sample gradient."""
    t = np.arange(-win // 2, n, win // 4)
    ie = t[:, None] + np.arange(win)[None, :]
    taper = np.hanning(win)
    f = 48000 * np.arange(win // 2 + 1) / win
    edges = [
        0,
        75,
        190,
        350,
        450,
        630,
        800,
        1000,
        1250,
        1460,
        1700,
        2000,
        2300,
        2610,
        2930,
        3270,
        3640,
        4160,
        4550,
        5000,
        5580,
        6150,
        6700,
        7400,
        8060,
        9000,
        10000,
        11200,
        12600,
        14300,
        16200,
        18400,
        24001,
    ]
    limits = np.unique(np.searchsorted(f, edges))
    weights = np.repeat(np.arange(len(limits) - 1), np.diff(limits))
    norm = np.sqrt(win * win) * 0.5

    def spec(y):
        F = np.fft.rfft(np.pad(y, win)[ie + win] * taper) / norm
        p = np.add.reduceat(F.real**2 + F.imag**2, limits[:-1], axis=1)
        return F, p

    def grad(F, err):
        v = F * err[:, weights] * win / norm
        v[:, [0, -1]] *= 2
        wave = np.fft.irfft(v) * taper
        return np.bincount((ie + win).ravel(), wave.ravel(), minlength=n + win)[win : win + n]

    return spec, grad


def optimize_noise(name, attacks, modes, res, seed):
    """Match the evolving spectrum with two noise filters and fixed modal phases.

    A shared seed makes the firmware deterministic. Compare to mean power, so
    imperfect alignment between repeated hardware hits doesn't mute the treble.
    """
    n = attacks.shape[1]
    dm = attacks.mean(0)
    tt = np.arange(n)
    t = tt / 48000
    times, gains, old, Z = noise(name, res, seed, attacks - dm)

    def E(t):
        win = []
        for k in range(1, len(t) - 1):
            win.append(np.interp(tt, t[k - 1 : k + 2], [0.0, 1.0, 0.0]))
        return np.array(win)

    windows = E(times) * gains[1:-1, None]
    ne = len(windows)

    def errmodel():
        result = []
        for win in [1024, 2048, 4096]:
            f, g = spectrum(n, win)
            target = np.mean([f(x)[1] for x in attacks], 0)
            eps = target.max() * 1e-7
            linear = (target + eps) ** 0.5
            weight = ((target + target.max() * 1e-4) / target.max()) ** (-0.14)
            norm = (linear * linear * weight).sum()
            result.append((f, g, linear, eps, weight / norm))
        return result

    targets = errmodel()

    def score(x):
        loss = 0
        grad = np.zeros(n)
        for f, g, target, eps, weight in targets:
            F, p = f(x)
            y0 = np.sqrt(p + eps)
            e = (y0 - target) * weight
            loss += np.sum((y0 - target) * e)
            grad += g(F, e / y0)
        return loss, grad

    coeff = []
    # use fixed phases for the stable part: only alter amplitudes
    for i, frequency, a, b in modes:
        X, Y = basis(frequency, env(shapes(name)[int(i)], n), t)
        coeff.append(a * X + b * Y)
    C = np.array(coeff)
    strengths = np.linalg.norm(C, axis=1) / np.linalg.norm(C)
    h = len(old)
    b0 = np.r_[np.ones(len(C)), old, np.ones(ne)]
    # Start with a quiet second band that grows toward the end.
    b0 = np.r_[b0, np.zeros(h), np.linspace(0, 1, ne)]
    bounds = [(0.75, 1.4)] * len(C) + [(-2.0, 2.0)] * h + [(0.1, 2.0)] * ne
    bounds += [(-1.6, 1.6)] * h + [(-1.25, 1.75)] * ne
    reg = np.r_[0.20 * strengths**2, np.repeat(1e-4, h), np.repeat(1e-5, ne)]
    reg = np.r_[reg, np.repeat(1e-4, h), np.repeat(1e-5, ne)]

    def mix(weights, bank):
        return np.einsum("i,ij->j", weights, bank)

    def project(bank, weights):
        return np.einsum("ij,j->i", bank, weights)

    def loss(beta, emit=False):
        m = beta[: len(C)]
        pairs = beta[len(C) :].reshape(2, h + ne)
        y0 = mix(m, C)
        fs = []
        for group in pairs:
            p, amp = group[:h], group[h:]
            x = mix(p, Z)
            a = mix(amp, windows)
            y0 += x * a
            fs.append((x, a))
        if emit:
            out = modes.copy()
            out[:, 2:] *= m[:, None]
            X = []
            for q in pairs:
                X.append((list(zip(times.astype(int), gains * np.r_[0.0, q[h:], 0.0])), q[:h]))
            return out, X, y0
        total, g = score(y0)
        d = [project(C, g)]
        for x, a in fs:
            d.extend([project(Z, g * a), project(windows, g * x)])
        return total + np.sum(reg * (beta - b0) ** 2), np.concatenate(d) + 2 * reg * (beta - b0)

    ans = so.minimize(
        loss,
        b0,
        jac=True,
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": 185, "ftol": 5e-10},
    )
    if not np.isfinite(ans.fun) or ans.fun > loss(b0)[0]:
        raise ValueError(f"{name} spectral fit diverged")
    return loss(ans.x, True)


def fmt(a):
    return f"{float(a):.8e}f"


quiet = dict(hat=0.46, open=0.5, snare=0.72, shaker=0.333, ride=0.5, clap=0.5, tamb=0.5, soft=1)


def emit(data, out):
    def write(line):
        print(line, file=out)

    write("/* Generated by tools/ds64_noise.py. Hz and quadrature strengths per envelope. */")
    patches = []
    offset = 0
    max_modes = 0
    for index, (name, modes, res, attacks) in enumerate(data):
        seed = 2026 + index
        y = attacks.mean(0)
        modes, noise_groups, test = optimize_noise(name, attacks, modes, res, seed)
        gain = np.sqrt(np.mean(attacks**2) / np.mean(test**2))
        peak = np.max(abs(test)) * gain * 1.03
        groups = []
        max_modes = max(max_modes, len(modes))
        seqs = [[(round(t * 48), a) for t, a in seq] for seq in shapes(name)]
        for i, seq in enumerate(seqs + [k for k, _ in noise_groups]):
            taps = "NULL"
            ms = modes[modes[:, 0] == i, 1:]
            tag = f"{name}{i}"
            table = tag + "_modes"
            if len(ms):
                write(f"static const Mode {table}[] = {{")
                for f, a, b in ms:
                    write(f"    {{{f:.4f}f, {fmt(a)}, {fmt(b)}}},")
                write("};")
            elif i < len(seqs):
                continue
            else:
                table = "NULL"
                taps = tag + "_taps"
                coeffs = ", ".join(fmt(v) for v in noise_groups[i - len(seqs)][1])
                write(f"static const float {taps}[TAPS/2+1] = {{{coeffs}}};")
            write(f"static const Knot {tag}_env[] = {{")
            for t, a in seq:
                write(f"    {{{t}, {fmt(a*gain)}}},")
            write("};")
            groups.append(f"    {{{table}, {tag}_env, {taps}, {len(ms)}, {len(seq)}}},")
        write(f"static const Group {name}[] = {{")
        for row in groups:
            write(row)
        write("};")
        bit = "BRUSH" if name == "soft" else name.upper()
        patches.append(
            f"    {{DS64_{bit}, {offset}, {len(y)}, {seed}, {name}, {len(groups)}, {fmt(peak)}, {fmt(quiet[name])}}},"
        )
        offset += len(y)
    write(f"enum {{ DS64_FRAMES = {offset}, DS64_MAX_MODES = {max_modes} }};")
    write("static const Patch patches[DS64_NOISE_COUNT] = {")
    for row in patches:
        write(row)
    write("};")


def fit(audio):
    for name in VOICES:
        attacks = capture(audio, name)
        modes, res = search(name, attacks.mean(0))
        print(name, len(modes), "modes", flush=True)
        yield name, modes, res, attacks


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("wav", type=Path)
    cli.add_argument("patches", type=Path)
    args = cli.parse_args()
    audio = read(args.wav)
    with args.patches.open("w") as out:
        emit(fit(audio), out)
