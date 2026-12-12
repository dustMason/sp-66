# Mini Pops 7 rhythms

The [Korg owner's manual](https://www.korg.com/us/support/download/manual/1/402/4020/)
has a score for each of the 20 presets on page 4. The firmware keeps the
panel order, the differences between the two bars of a phrase, and the two
snare and two cymbal articulations. The chart calls the short noise pulse
HH. Korg also calls it maracas in the balance control instructions.

| Button | Bank A | Bank B |
| ---: | --- | --- |
| 1 | Waltz | Jazz Waltz |
| 2 | Samba | Meringue |
| 3 | Mambo | Cha-Cha |
| 4 | Rumba | Beguine |
| 5 | Tango | Habanera |
| 6 | Bossa Nova | Slow Rock |
| 7 | Rock 1 | Rock 2 |
| 8 | Rock 3 | Rock 4 |
| 9 | March 2/4 | March 6/8 |
| 10 | Swing | Latin Swing |

## The rhythm clock

The [MP-7 circuit diagram](https://analogpolyphonic.com/public/files/mini-pops-7-schematic-mp-7-over-all-circuit-diagram.pdf)
shows one counter feeding a diode matrix. Each beat has four positions.
Numbered pulses are eighth notes. A prime adds one sixteenth. In
[`mp7_patterns.c`](../src/mp7_patterns.c), each bit selects one position in
the two-bar cycle. For example, Rumba plays the clave on pulses 1, 4, 7,
11 and 13. Bossa Nova plays the rim on 1, 4, 7, 11 and 14.

The SP-1 plays 24 ticks per beat, including when following MIDI clock.
Both waltzes use three beats. The marches and Slow Rock divide each beat
into three, with four beats per firmware bar. This keeps the full march
phrase and the percussion faders in sync. Both Swing presets put the late
cymbal strokes three quarters of a beat after beats two and four.

Combined rhythms share the same counter. Simultaneous triggers of one
voice become one strike. Selecting a waltz shortens the bar for all
buttons. Selecting either march or Slow Rock puts every button on the
triplet grid. The model treats the counter's rapid feedback transitions
as simultaneous pulses. For a waltz it joins the starts of the second
and third quarters, then continues through the third and fourth. For
triplets it joins the final two sixteenths of each beat. These rules are
inferred from the circuit and the recorded percussion. We verified the
Beguine and Slow Rock combination below. Other mixed-meter combinations,
especially with a waltz, remain predictions.

## The three percussion faders

These parts run once per bar even when several buttons are down. Quijada
strikes on the last beat. Tambourine plays on the beat and halfway to
the next, or two thirds of the way in triplets. The hat is about 3.5 dB
louder on Rumba's extra sixteenth and the middle triplet of each Slow
Rock beat. Neither position coincides with a tambourine trigger.

The guiro alternates a long scrape with two short ones. The long scrape
lasts 15 ticks, the short ones 3 ticks each. In a waltz there are two long
scrapes followed by the short pair. In triplets the guiro alternates a
16-tick scrape with one 4-tick scrape. The gate follows the clock while
the individual teeth sound at their own rate.

## Checks against hardware recordings

[DavidH's Korg Mini Pops 7 recording](https://www.infinitesimal.eu/synth/article86/korg-minipops-7-video-demo-and-sample-pack)
covers both banks on one machine. The downbeats and measured beat lengths
are in [`compare_mp7.py`](../tools/compare_mp7.py).
The optional [recording test](../tests/check_mp7_recording.py) reads
`Korg Mini Pops 7.wav` from that archive. It checks the file hash, then
compares the compiled C triggers with the audio. With NumPy, SciPy and
SoundFile installed, run

```sh
make
python3 tests/check_mp7_recording.py "work/Korg Mini Pops 7.wav"
```

* Kick, conga, both bongos, clave, rim and cowbell matched **466 strikes
  and 7,934 rests** over four consecutive bars of each preset. The test
  measures the amplitude at each instrument's ringing frequency and
  uses one fixed detection threshold per instrument.
* Snare, cymbal and hat together matched **141 occupied and 159 empty
  positions** using the median 9–14 kHz attack energy across the four bars.
  This detects whether at least one of these voices fired. The Korg score
  distinguishes instruments and articulations on overlapping hits.
* Three bars starting at 705.838 seconds match Beguine plus Slow Rock.
  All 48 pitched strikes and 204 rests match. The hat sounds on all 12
  triplet positions.

We also checked the guiro gates against the
[Reverb Univox SR-95 recordings](https://reverb.com/item/15814083-reverb-univox-sr-95-sample-pack),
especially loops 1, 12 and 17. For the main rhythms we followed the Korg
where the recordings differ. For instance, Univox loop 7 pairs the Rumba
clave with the Beguine bongos. On the Korg the patterns are distinct.

The regular [rhythm tests](../tests/test_mp7_patterns.c) compare every
tick with a separate transcription of the played parts. They run under
`make test` without any recordings. The recording checks above measure
trigger placement. The [mixer comparison](../tools/compare_mp7.py)
measures the synthesized audio.
