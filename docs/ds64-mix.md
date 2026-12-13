# Drumstar 64 sound

The [stereo hardware demo](https://www.youtube.com/watch?v=FSTAfUqss34)
lets us isolate hits even during a rhythm. Most sounds occupy just one
channel. SP-66 keeps those placements through headphones and folds both
channels into the speaker. All 19 voices are synthesized. During the build,
a [native C program](../tools/ds64_bank.c) renders 18 waveforms from the
model coefficients. The application contains those waveforms and the
scores. The SP-1 reads the hits directly from flash. No recorded audio
or Elka ROM data is needed to build or run it.

## How it works

- Ten pitched sounds use 519 sine components in total. Each has a frequency,
  phase, amplitude and Gaussian envelope with separate rise and fall times.
  This captures changes in pitch and attack shape within a single hit.
  The [tone generator](../tools/ds64_bank_tone.c) renders them at 36 kHz
  in 69,644 bytes of signed 16-bit audio. The player interpolates to 48 kHz.
- The upper fill tom plays the low tom an octave higher. Either tom stops
  the previous one. The short sounds called `high` and `mid` in the
  score are separate percussion voices.
- Eight sounds combine ringing tones with seeded noise. Two 25-tap
  filters and independent envelopes shape the noise through the attack
  and decay. The [noise generator](../tools/ds64_bank_noise.c) renders
  these at 48 kHz in 89,184 bytes with square-root compression.
  Open hat, closed hat and ride cut each other short.
- The kick sits near the center, slightly louder on the right. Snare,
  hats, toms, high percussion, cowbell, block and tambourine play left.
  Ride, clap, shaker, brush, rim, mid percussion, two bells and clave
  play right. The upper tom’s position is inferred from the low tom.
  Each channel rounds off loud peaks before the speaker mix is formed.

The balance fader changes the level of new hits. At the center all voices
play at their fitted levels. At either end the kick falls to 60%, one group
rises to 125% and the other group falls silent. This curve is an SP-66
approximation. The placement of a part in the stereo mix is independent
of which group the fader controls.

## Comparison with the recordings

The [report](../outputs/ds64-mix.json) contains cues, per-band differences
and results for each passage and sound. The table gives medians. A cosine
of 1 means that the measured amplitude patterns match up to scale.
An absolute level error of 0 dB means the band levels match.

| Comparison | Cosine | Cosine above 1,090 Hz | Mean absolute band error |
| --- | ---: | ---: | ---: |
| Stereo, 41 passages from 40 variations | 0.99856 | 0.99694 | 0.376 dB |
| Same passages folded to mono | 0.99879 | 0.99700 | 0.397 dB |
| Separate attacks of 18 voices | 0.99928 | 0.99738 | 1.106 dB |
| Second recording, 17 bars | 0.99427 | 0.98525 | 0.863 dB |

The C sequencer plays the first recording at 86.001 BPM with balance
centered. The script removes the shared 2.5× instrument gain and uses
the same amplitude scale for every passage. On
[Kory Westerhold’s mono recording](https://www.youtube.com/watch?v=FAuJajkJLVc),
one balance setting of 0.40 and gain of 0.67 cover two intros, eight fills
and seven regular bars at about 110 or 120 BPM.

The analysis uses 64 ms Hann windows spaced 12 ms apart, in 15 bands
from 35 Hz to 18 kHz. Stereo keeps left and right as separate rows for
the cosine. Band error compares the mean power over the passage,
excluding bands more than 40 dB below the strongest reference band.

Spectral agreement can hide differences in the actual waveform.
After alignment, correlation is 0.99936 for the kick, 0.94184 for snare,
0.91611 for clap, 0.82514 for ride and 0.43989 for open hat. The synthesized
noise differs most on cymbals and shakers. The upper fill tom is only
clear in the second recording. Across four 118 ms attacks its waveform
correlation is 0.95260 and its band error is 1.785 dB.

These recordings informed the tuning. The attack checks use other hits
from the same performances. The measurements cover only the audible selections
and intervals. See the [rhythm guide](ds64-rhythms.md) for the partial
transcriptions, original arrangements and borrowed fills.

## Repeat the checks

Start with local copies of the two demos. The cue times assume the full
recordings. These are the SHA-256 hashes of the WebM inputs used here.

| Video ID | SHA-256 |
| --- | --- |
| `FSTAfUqss34` | `3d55d5b19b7d274518a4f84e949fe6c386ffc03b1e3bd9de8e32d04f3ae70f26` |
| `FAuJajkJLVc` | `7d1ca8a5c7da2befcd531b81b11ad78abf6deff2883d06ad385014d16b8ac0f6` |

```sh
make all test ds64-headroom
ffmpeg -i work/FSTAfUqss34.webm -ar 48000 -ac 2 -c:a pcm_f32le work/full.wav
ffmpeg -i work/FAuJajkJLVc.webm -ar 48000 -ac 1 -c:a pcm_f32le work/fills.wav
python3 tools/compare_ds64.py work/full.wav --fills work/fills.wav --report work/ds64-mix.json
```

To repeat the fit, write fresh coefficient tables outside the source tree.
Both reproduced the checked-in tables byte for byte on the development Mac.

```sh
python3 tools/ds64_tone.py work/full.wav work/ds64_tone.inc
python3 tools/ds64_noise.py work/full.wav work/ds64_noise.inc
cmp src/ds64_tone.inc work/ds64_tone.inc
cmp src/ds64_noise.inc work/ds64_noise.inc
```

## SP-1

Both `make` and `west build` compile and run the same generator. It
writes `ds64_samples.c` into the build directory. Changing a model table
or the generator triggers a rebuild. The ARM linker places the waveforms,
voice descriptors and decompression table in read-only flash. Only the
playback positions, levels and mix buffers need RAM for Drumstar.
The TR-66 and Mini Pops still synthesize in real time. Master volume
starts at 15 of 15 on every boot and carries across instrument changes.

| Zephyr 4.3.1 build | Application flash | RAM |
| --- | ---: | ---: |
| Synthesis at boot (`31d68ef`) | 190,540 bytes | 199,752 bytes |
| Synthesis at build time | 323,064 bytes | 35,912 bytes |

Generating the bank on the build host frees 160 KiB of RAM. The firmware
uses 35.37% of the 892 KiB application slot. The bank, including the
tables, occupies 160,140 bytes. The larger application takes more data
to upload. It skips about 104 million ARM instructions and 131 pauses
for watchdog and USB service that the old generator needed on startup.
The watchdog, USB and Function shutdown remain active.

The [SP-1](https://github.com/timknapen/SP-1-dev/wiki/Hardware-overview)
has 1 MiB of internal flash and a separate 4 GB eMMC. Our
[partition map](../firmware/boards/teenageengineering/stem_player/stem_player.dts)
reserves 128 KiB for the bootloader and leaves the final 4 KiB page alone.
This build leaves 590,344 bytes (576.5 KiB) for additional code and sounds
in the application slot. SP-66 leaves the eMMC untouched. The linker
allocates 35.1 KiB of the 256 KiB of RAM.

Clang and GCC on the development Mac produced identical banks. The
desktop Drumstar demo and comparison report stayed byte-identical.
Rounding in the previous ARM build differed by one quantization step
at 39 of 34,822 pitched frames and 515 of 89,184 noise frames.

The full-volume sweep covers every variation at 50, 120 and 200 BPM
with balance at the center and both ends. Each pass includes an intro,
four regular bars and two fills. The peaks were 0.414 of full scale
on the left, right and mono outputs across 516,096,000 frames. No clipping.

An ARM emulator exercised the compiled output routine at 200 BPM, including
18 Drumstar rhythms, intros, all eight fills, a jack change and both
Mini Pops banks with all ten buttons pressed. The largest estimated costs
per 64 frames were 43,642 cycles for Drumstar and 71,207 for Mini Pops.
The nominal budget is 85,333 cycles. Timing on the board also depends on
flash access, interrupts and peripheral activity. In the Drumstar cases
the RMS difference from the desktop output was at least 61 dB below
the signal. See the [physical startup tests](../README.md#hardware-status-and-diagnostics)
for both builds.
