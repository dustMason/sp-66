# How closely does the Mini Pops mix match?

Across 20 presets, the median error in the level of the frequency bands was
**0.49 dB**. Two repeats on the recorded Korg differed by **0.15 dB** on the
same measure. Jazz Waltz had the largest mean error at 0.72 dB. Beguine
and Slow Rock played together differed by 0.34 dB.

| Comparison | Time and frequency cosine | Mean absolute band error |
| --- | ---: | ---: |
| C versus Korg, median of 20 rhythms | 0.99699 | 0.49 dB |
| Korg versus itself, median of 20 rhythms | 0.99726 | 0.15 dB |
| C versus Korg, Beguine + Slow Rock | 0.99743 | 0.34 dB |

The [full report](../outputs/mp7-mix.json) gives the signed errors, playback
settings and recording positions for each preset.

## Method

1. Start with [DavidH's recording of a Korg Mini Pops 7](https://www.infinitesimal.eu/synth/article86/korg-minipops-7-video-demo-and-sample-pack).
   Extract the mono WAV. The script checks its SHA-256.
2. Pick four consecutive bars with relatively stable slider levels. Use
   the downbeat and measured beat length to run the C sequencer at that tempo.
3. Estimate master level, balance and the three extra percussion levels on
   the first two bars. The estimate includes interference between voices
   driven by the same noise source. The voice coefficients and relative
   levels are fixed across presets.
4. Render again with a different noise seed. Compare the next two bars with
   the Korg, keeping the same controls. Compare the two pairs of recorded
   bars with each other for context.

Each analysis window is 64 ms long, spaced 12 ms apart. The cosine compares
amplitudes over time in 15 bands from 35 Hz to 18 kHz. A value of 1 means
the two time and frequency profiles are proportional. Loud sounds such as
the kick have a large influence. Above 1.09 kHz alone, the median is 0.98374.
The dB measure gives each band equal weight after averaging its power over
the two bars. It excludes bands more than 40 dB below the strongest band.

These are calibration checks on one Korg. The second pair of bars tests
the panel estimate. We used the same recording to tune the voices and
compare revisions. The scores do not measure perceptual identity or
performance on a different machine. The quijada and guiro pulse spacing,
noise, slider movements and analog tuning vary within the recording.

## Repeat the checks

With NumPy, SciPy and SoundFile installed, run

```sh
make test all render
ref="work/Korg Mini Pops 7.wav"
python3 tests/check_mp7_recording.py "$ref"
python3 tools/mp7_tones.py "$ref"
python3 tools/mp7_noise.py "$ref"
python3 tools/compare_mp7.py "$ref" --report work/mp7-mix.json
```

The [score](mp7-rhythms.md), [resonators](mp7-tone.md) and
[noise gates](mp7-noise.md) have separate checks. The mixer also softens
the kick on the quijada pulse, even with quijada turned down. This models
a measured dip of about 5%, or 11% when conga and cowbell coincide.

## Two-machine SP-1 build

Only one instrument renders at a time. Both instruments initialize before
playback. Switching on the downbeat clears the incoming resonators and
ramps the previous output sample to zero over 2 ms. Shared transport and
the fractional clock phase continue across the switch.

In a host headroom check, 2,310 two-bar renders peaked at 0.647 full scale
with balance, percussion and master volume at maximum. This covered every
nonempty button combination in either bank at 200 BPM, plus combinations
of 1, 2, 9 and 10 buttons at 50 and 120 BPM.

The earlier TR-66 and Mini Pops image built with Zephyr 4.3.1 used about 148 kB of flash and
35 kB of RAM. An ARM emulator ran the compiled audio loop with all ten
buttons in each bank at 200 BPM. See the [three-machine build](ds64-mix.md#sp-1)
and [hardware test](../README.md#hardware-status-and-diagnostics) for current figures.
