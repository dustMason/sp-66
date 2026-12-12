# Drumstar 64 rhythms

From TR-66, flick the SP-1 rocker up twice. Fader 4 selects the row.
Fader 3 selects a button from 1 at the bottom to 8 at the top.
Tap T1–T4 for the variation. Start with Fader 2 centered to hear all parts.

## Which variations came from the Elka?

The 64 selections have distinct scores. We heard 43 variations on hardware
recordings, including several partial phrases. The other 21 are original
SP-66 arrangements in the same style. The selected track LED blinks briefly
once a second for an arrangement. Among the other three LEDs, dim means
transcribed and dark means arranged.

| Row | Button | Rhythm in the host renderer | Transcribed | SP-66 arrangement | Fill |
| --- | --- | --- | --- | --- | --- |
| 1 | 1 | `waltz` | 2 | 1, 3, 4 | Slow Rock |
| 1 | 2 | `tango` | 2 | 1, 3, 4 | Disco A |
| 1 | 3 | `march` | 2 | 1, 3, 4 | Disco A |
| 1 | 4 | `swing-fox` | 2 | 1, 3, 4 | Slow Rock |
| 1 | 5 | `boogie` | 1, 2 | 3, 4 | Slow Rock |
| 1 | 6 | `swing-rock` | 2 | 1, 3, 4 | Slow Rock |
| 1 | 7 | `slow-rock` | 1–4 | — | Slow Rock |
| 1 | 8 | `blues-rock` | 1–4 | — | Slow Rock |
| 2 | 1 | `funk` | 1–4 | — | Funk |
| 2 | 2 | `16-beat` | 1–4 | — | 16 Beat A/B |
| 2 | 3 | `disco` | 1–4 | — | Disco A/B |
| 2 | 4 | `beguine-rhumba` | 1, 2, 3 | 4 | Latin |
| 2 | 5 | `cha-cha` | 1, 4 | 2, 3 | Latin |
| 2 | 6 | `latin` | 1–4 | — | Latin |
| 2 | 7 | `bossa-nova` | 2, 3, 4 | 1 | Samba |
| 2 | 8 | `samba` | 1–4 | — | Samba |

Append the variation number when rendering. For example, this plays
four bars of 16 Beat 3 and replaces the second bar with a fill.

```sh
make render
work/build/tr66-render work/16-beat.wav ds64 16-beat-3 fill 120 4
```

## Sources

[Elka’s 1986 advertisement](https://www.muzines.co.uk/ad/11511) lists
the Drumstar 64, Drumstar 80 and OMB 5 separately. All three recordings
used here are of the 64.

- The [stereo panel demonstration](https://www.youtube.com/watch?v=FSTAfUqss34)
  supplies 41 clean passages for 40 variations. The selector often moves
  midway through a phrase. Latin 3 has only half a bar clear of a switch.
  Where a phrase runs out, SP-66 repeats or completes it from the audible
  rhythm. The [cue sheet](../tools/compare_ds64.py) identifies the exact
  intervals and excludes transitions.
- [Kory Westerhold’s demonstration](https://www.youtube.com/watch?v=FAuJajkJLVc)
  adds Funk 2 at 0:20 and Latin 2 at 3:34. It also supplies the intros
  and eight fills.
- [Alex Graham’s Boogie demonstration](https://www.youtube.com/watch?v=SqROZJTgSAo&t=158s)
  adds Boogie 1 at 2:38–2:52. The tempo changes in this room recording.
  The placement of the extra kick on the last swing pulse is approximate.

## Timing, intro and fills

Fader 1 counts quarter notes at 50–200 BPM. All Drumstar scores run for
96 MIDI clocks per bar at 24 clocks per quarter. Waltz divides that bar
into two groups of three, with strokes on clocks 0, 16, 32, 48, 64 and 80.
Tango 2 and March 2 roll on clocks 84 through 94, two clocks apart, every
other bar. Waltz 2 adds a stroke on clock 60 of bar 2 and rolls on bar 4.

Tap Function while stopped to arm or cancel an intro. It plays two accented
kicks and two snare doubles, then starts the rhythm on bar 1. The doubles
are two clocks apart in Funk and four in Slow Rock. SP-66 uses the wider
spacing for Waltz, Swing Fox, Boogie and Swing Rock as well.

Tap Function during playback to replace the next bar with a fill. In
16 Beat and Disco, fills A and B occur on even and odd phrase bars
respectively, an assignment inferred from the demonstration. Latin keeps
the selected variation’s first hit. Ten families borrow another family’s
fill as shown above. The original can change rhythm partway through a bar.
SP-66 waits for the downbeat so the controls stay in time with USB MIDI.

See the [scores](../src/ds64_patterns.c), [fill events](../src/ds64.c)
and [sound comparisons](ds64-mix.md).
