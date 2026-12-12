#include "controls.h"

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static void scans(Tr66Controls *c, Tr66Sequencer *s, Tr66Input in)
{
    for (int i = 0; i < 4; ++i)
        assert(!tr66_controls_scan(c, s, in));
}

static void controls(void)
{
    Tr66Sequencer s;
    Tr66Controls c;
    tr66_seq_init(&s, 48000, 9);
    tr66_controls_init(&c);
    Tr66Input in = {.fader = {1500, 2048, 2500, 4095}, .side = TR66_KEY_B};
    scans(&c, &s, in);
    unsigned tempo = s.increment;
    assert(s.next_engine == ENGINE_MP7 && s.next_mp7_patterns == (1u << 6));
    in.track = TR66_KEY_T2;
    in.side = TR66_KEY_NONE;
    scans(&c, &s, in);
    in.track = TR66_KEY_NONE;
    in.fader[3] = 0;
    scans(&c, &s, in);
    assert(s.mini.gain[MP7_GUIRO] > 0 && s.mini.gain[MP7_TAMBOURINE] == 0);
    assert(s.mini.gain[MP7_QUIJADA] == 0 && (sp66_controls_leds(&c, &s, 0) & 63) == 29);
    in.track = TR66_KEY_T4;
    in.fn = true;
    scans(&c, &s, in);
    assert((sp66_controls_leds(&c, &s, 0) & 192) == 192);
    in.track = TR66_KEY_NONE;
    in.fn = false;
    in.fader[2] = 4095;
    scans(&c, &s, in);
    assert(s.next_mp7_patterns == ((1u << 6) | (1u << 9)));
    in.track = TR66_KEY_T4;
    scans(&c, &s, in);
    assert(s.next_mp7_patterns == ((1u << 16) | (1u << 19)));
    in.fn = true;
    in.track = TR66_KEY_NONE;
    scans(&c, &s, in);
    in.fn = false;
    scans(&c, &s, in);
    assert(s.next_mp7_patterns == (1u << 19));
    in.side = TR66_KEY_A;
    scans(&c, &s, in);
    assert(s.next_engine == ENGINE_TR66 && s.increment == tempo);
    assert(c.request.arrange == TR66_ARRANGE_AUTO && c.mp7_held == 2);
}

static void clock_switch(void)
{
    Tr66Sequencer s;
    tr66_seq_init(&s, 48000, 13);
    Tr66Selection rhythm = {TR66_MAMBO, TR66_OFF, TR66_ARRANGE_B};
    tr66_seq_select(&s, rhythm);
    unsigned ms = 0;
    Tr66MidiEvent pulse = {.status = TR66_MIDI_CLOCK};
    tr66_seq_midi_event(&s, (Tr66MidiEvent){.status = TR66_MIDI_START}, ms);
    tr66_seq_midi_event(&s, pulse, ++ms);
    assert(!sp66_seq_minipops(&s, 0) && !sp66_seq_minipops(&s, 1u << 20));
    assert(sp66_seq_minipops(&s, 1));
    for (unsigned n = 1; n < 96; ++n) {
        tr66_seq_midi_event(&s, pulse, ++ms);
        assert(s.tick == n && s.engine == ENGINE_TR66);
    }
    tr66_seq_midi_event(&s, pulse, ++ms);
    assert(s.engine == ENGINE_MP7 && s.tick == 0 && s.bar == 0 && s.bar_ticks == 72);
    tr66_seq_midi_event(&s, (Tr66MidiEvent){.status = TR66_MIDI_STOP}, ++ms);
    tr66_seq_midi_event(&s, (Tr66MidiEvent){TR66_MIDI_POSITION, 23}, ++ms);
    tr66_seq_midi_event(&s, (Tr66MidiEvent){.status = TR66_MIDI_CONTINUE}, ++ms);
    tr66_seq_midi_event(&s, pulse, ++ms);
    assert(s.bar == 1 && s.tick == 66);
    tr66_seq_select(&s, rhythm);
    for (int i = 0; i < 6; ++i)
        tr66_seq_midi_event(&s, pulse, ++ms);
    assert(s.engine == ENGINE_TR66 && s.bar == 0 && s.tick == 0 && s.bar_ticks == 96);
    assert(s.midi_follow && s.running);
    tr66_seq_midi_event(&s, (Tr66MidiEvent){.status = TR66_MIDI_STOP}, ++ms);
    sp66_seq_minipops(&s, 1u << MP7_RUMBA);
    tr66_seq_midi_event(&s, (Tr66MidiEvent){.status = TR66_MIDI_CONTINUE}, ++ms);
    tr66_seq_midi_event(&s, pulse, ++ms);
    assert(s.engine == ENGINE_MP7 && s.tick == 0 && s.midi_follow);
}

static void render_switch(void)
{
    Tr66Sequencer a, b;
    tr66_seq_init(&a, 48000, 5);
    tr66_seq_select(&a, (Tr66Selection){TR66_WALTZ, TR66_OFF, TR66_ARRANGE_AUTO});
    tr66_seq_start(&a);
    assert(sp66_seq_minipops(&a, 1u << 1));
    b = a;
    float x[127], y[127];
    for (int i = 0; i < 2800; ++i) {
        tr66_seq_render(&a, x, 127);
        tr66_seq_render(&b, y, 16);
        tr66_seq_render(&b, y+16, 111);
        assert(memcmp(x, y, sizeof x) == 0);
        assert(a.engine == ((a.frame > 72000) ? ENGINE_MP7 : ENGINE_TR66));
    }
    tr66_seq_stop(&a);
    for (int i = 0; i < 1200; ++i)
        tr66_seq_render(&a, x, 127);
    for (int i = 0; i < 127; ++i)
        assert(fabsf(x[i]) < 1e-5f);
}

static void voices(void)
{
    Mp7 m;
    mp7_init(&m, 48000, 9);
    for (unsigned v = 0; v < MP7_VOICE_COUNT; ++v) {
        float block[64], peak = 0;
        mp7_hit(&m, MP7_BIT(v));
        for (int j = 0; j < 500; ++j) {
            mp7_render(&m, block, 64);
            for (int i = 0; i < 64; ++i) {
                assert(isfinite(block[i]));
                peak = fmaxf(peak, fabsf(block[i]));
            }
        }
        assert(peak > 0.01f && peak * tr66_line_gain < 1.0f);
        mp7_reset(&m);
        mp7_render(&m, block, 64);
        for (int i = 0; i < 64; ++i)
            assert(block[i] == 0);
    }
}

int main(void)
{
    controls();
    clock_switch();
    render_switch();
    voices();
    puts("SP-66 instrument, transport, controls and mix tests passed");
    return 0;
}
