# Mini Pops 7 pitched voices

[DavidH's Mini Pops 7 recording](https://www.infinitesimal.eu/synth/article86/korg-minipops-7-video-demo-and-sample-pack)
is the tuning reference. The RAR contains a mono, 44.1 kHz recording of the
machine. It starts with the adjustable percussion, then steps through the
presets. All recordings stay outside the firmware.

## Synthesis

Each strike excites three or four damped resonances in
[`mp7_tone.c`](../src/mp7_tone.c). Each component has a frequency, an amplitude
decay time, and two starting amplitudes that set the phase. Combining two
nearby frequencies with different decay times models the change in pitch
during a strike. A fast component shapes the leading edge. New strikes add to
the oscillation already in progress. A component stops after ten decay times.
All trigonometry runs at initialization.

The kick swells over its first cycle and rings near 61 Hz. The conga rings
near 196 Hz, the bongos near 423 Hz and 631 Hz, and the clave near 2.22 kHz.
The cowbell starts with a sharp 4.95 kHz ring over a longer 835 Hz tone. The
rimshot follows the very short 1.55 kHz sound on the Korg recording. In the
Univox SR-95 loops we checked, the corresponding hits sound like the cowbell.

The quijada has a quiet first knock, a stronger second knock, then a series
of knocks with a different tone. A free-running 27.5 Hz clock varies the gap
after the first knock. Fainter clicks of opposite polarity fall between some
of the louder ones. The layer decays at two rates.

The guiro repeatedly excites a 4.1 kHz resonance. The first tooth rings louder
than the others. The spacing changes over the stroke, with a small 100 Hz
modulation inferred from the measured tooth times. The pattern controls the
gate, so changing tempo changes the length of a stroke without speeding up
the individual teeth. Pitch drift on unusually long gates is extrapolated
and bounded.

## Reproduce the measurements

Extract `Korg Mini Pops 7.wav` into an ignored local directory. Its SHA-256 is
`4327598f28c33bab326df8eec74161b74c96d03cbc24f0f26de4a2e9a4883416`.
With NumPy, SciPy and SoundFile installed, run

```sh
make
python3 tools/mp7_tones.py "work/Korg Mini Pops 7.wav" --fit
```

Omit `--fit` to skip refitting the resonances. The script compares the
compiled 48 kHz C mixer with the recording at 44.1 kHz. It reports signed
waveform correlation and RMS level error, allowing a single alignment of
up to nine samples. The mix has one fixed overall gain for these comparisons.
The optional optimizer fits the frequencies and decay times by nonlinear
least squares and solves for the amplitudes linearly.

A rhythm recording rarely supplies a clean solo hit. The script aligns
repetitions, takes their median, and filters some tails to suppress noise
from simultaneous instruments. It subtracts the cowbell to isolate the kick
and the large bongo to isolate the clave. The separate strikes below come
from different events in the same recording. Two tests use combinations of
voices at their relative mix levels.

| Separate strike | Waveform correlation |
| --- | ---: |
| Kick | 0.9999 |
| Conga | 0.9971 |
| Kick + large bongo | 0.9988 |
| Small bongo + clave | 0.9976 |
| Rim | 0.9938 |
| Cowbell | 0.9594 |

On closely spaced conga hits, simple addition gives the wrong level and
decay for the second strike. The model projects the two resonances still
ringing onto the new attack, using their phase and amplitude. The fast
component keeps the output continuous. We inferred this response from
pairs at different spacings in the recording. The ratio of second to first
RMS level in the 160–240 Hz band is within 0.3 dB of the recording for
Mambo, Rumba, Cha Cha, Beguine and Latin Swing at the recorded tempos.
The script averages four pairs from each rhythm. This model approximates
the nonlinear response and bounds the effect on extremely rapid retriggers.

For the pulse trains, the whole waveform is sensitive to small variations in
the clock. The table also compares the spectra in 20 Hz bands and the
individual pulses after alignment. These excerpts are from the **calibration**
recording segments. The reset phase of the quijada clock matches this strike.

| Excerpt | Whole waveform correlation | Spectrum cosine | Median aligned pulse correlation |
| --- | ---: | ---: | ---: |
| Quijada, 370 ms | 0.986 | 0.999 | 0.9996 |
| Guiro, 320 ms | 0.879 | 0.994 | 0.9977 |
| Guiro, 56 ms | 0.824 | 0.970 | 0.9977 |

On **separate strikes**, the three quijada knock shapes score 0.976–1.000
and the first and later guiro teeth score 0.996–0.997. These pulse measurements
test the individual sounds independently of their spacing. Other strikes on
the recording vary in pitch, timing and level. The software approximates that
variation. These comparisons describe the host render of the engine and
exclude the SP-1's analog output path.
