# Mini Pops 7 snares, cymbals, hi-hat and tambourine

The two snares have a different attack. Rock 1 plays the louder SD1 together
with the hi-hat. Waltz plays the softer SD2 on its own. The long cymbal in
Waltz is CY1. Swing uses the shorter CY2. These names follow the
[Korg rhythm chart](https://www.korg.com/us/support/download/manual/1/402/4020/).
Korg also calls the hi-hat maracas.

## How the sounds are made

The [circuit diagram](https://analogpolyphonic.com/public/files/mini-pops-7-schematic-mp-7-over-all-circuit-diagram.pdf)
shows one white noise source feeding the percussion circuits.
[The C engine](../src/mp7_noise.c) shares a stream of pseudorandom noise
between six resonant filters. Each hit changes the filter gain, center
frequency and damping over time. Repeated hits sound different because
the noise keeps running. The firmware stores filter and envelope parameters
and generates the waveform at 48 kHz.

- The snares start with a short negative pulse that rebounds above zero.
  Averaging aligned strikes separates it from the noise. Three damped
  oscillations and a fast exponential model this pulse. SD1's noise band
  descends from about 5.1 to 4.2 kHz. SD2's rises from 3.5 to 5.1 kHz.
- Both cymbals emphasize the band around 5.9 kHz. CY1 has a pronounced
  attack and long tail. CY2 takes longer to reach its peak and fades faster.
- The hi-hat opens about 3 ms after the trigger. The accented hi-hat in
  Slow Rock and Rumba is about 3.6 dB louder. Matching the combined sound
  in Rock 1 and Habanera required lowering its gain about 2.6 dB when
  SD1 or CY1 fires with it.
- The tambourine starts with a narrow ring around 4.37 kHz. It swells
  and broadens over 30 ms, then narrows again as it rises to 4.55 kHz.

## Comparison with hardware

[DavidH's recording](https://www.infinitesimal.eu/synth/article86/korg-minipops-7-video-demo-and-sample-pack)
includes repeated patterns with the percussion sliders down and a section
with the tambourine by itself. These sections provide consistent levels
across instruments. We also checked the attacks and frequency ranges in the
[Korg MP-7 single hits](https://github.com/smpldsnds/drum-abuse-vol1/tree/58a9b6246d232d862fad15e06c97a4a030655017/samples/korg-minipops-series/5/Korg%20MP-7/1).
That collection numbers its long and short cymbals in the opposite order.

Extract DavidH's `Korg Mini Pops 7.wav` locally. With NumPy, SciPy and
SoundFile installed, run

```sh
make
python3 tools/mp7_noise.py "work/Korg Mini Pops 7.wav" --fit
```

[The script](../tools/mp7_noise.py) checks the source hash and includes the
onset positions. The optional fit estimates resonances in selected windows
and fits the two snare pulses together. The shipped envelopes also include
adjustments for filter settling, joint triggers and the measured decay.

The comparison uses 180 recorded strikes and 128 independent C renders per
row. It averages their energy over time and frequency. One fixed recording
gain applies to every instrument. In the rows without a snare, a 1 kHz
high-pass filter on both signals excludes the kick and low frequency noise.
The first row includes the hi-hat because it plays on the SD1 backbeat.
HH+ denotes the louder offbeat in Slow Rock.

| Trigger | Recorded hits | Energy difference, dB | Spectrum error, dB | Envelope error, dB | Time to 90% energy, ms (hardware / C) |
| --- | ---: | ---: | ---: | ---: | ---: |
| SD1 + HH | 41 | −0.01 | 0.11 | 0.14 | 66.46 / 67.30 |
| SD2 | 21 | −0.02 | 0.20 | 0.25 | 60.39 / 60.09 |
| CY1 | 8 | +0.09 | 0.32 | 0.41 | 153.36 / 153.15 |
| CY2 | 16 | +0.05 | 0.22 | 0.19 | 62.95 / 63.15 |
| HH | 18 | +0.13 | 0.30 | 0.21 | 17.57 / 17.78 |
| TAM | 37 | +0.04 | 0.42 | 0.22 | 49.16 / 49.14 |
| HH+ | 32 | +0.07 | 0.58 | 0.31 | 17.62 / 17.78 |
| CY1 + HH | 7 | −0.10 | 0.33 | 0.49 | 135.46 / 133.20 |

Spectrum error averages the absolute level difference across third-octave
bands from 40 Hz to 20.48 kHz. Envelope error does the same across time
windows that widen toward the tail. Both skip bins below 0.1% of total
reference energy in both signals.

These results describe the match to one machine used for tuning. They
measure average levels, brightness and decay. Individual noise waveforms,
unmeasured combinations and very quiet tails can differ. Retriggering
restarts a voice's gate. The model approximates shared circuit behavior
through the common noise source and measured gain changes.
