#include "controls.h"
#include "ds64_bank.h"

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static void bank(void)
{
    uint32_t voices = 0;
    const Ds64TonePatch *low = NULL, *tom = NULL;
    for (unsigned i = 0; i < DS64_TONE_COUNT; ++i) {
        const Ds64TonePatch *p = &ds64_tone_patches[i];
        assert(p->voice < DS64_VOICE_COUNT && p->frames > 0 && p->frames < 65536);
        assert(ds64_tone_wave[p->offset + p->frames] == 0);
        voices |= DS64_BIT(p->voice);
        if (p->voice == DS64_LOW) low = p;
        if (p->voice == DS64_TOM) tom = p;
    }
    assert(low && tom && low->offset == tom->offset && low->frames == tom->frames);
    for (unsigned i = 0; i < DS64_NOISE_COUNT; ++i) {
        const Ds64NoisePatch *p = &ds64_noise_patches[i];
        assert(p->voice < DS64_VOICE_COUNT && p->frames > 0 && p->frames < 65536);
        voices |= DS64_BIT(p->voice);
        for (unsigned j = 0; j < p->frames; ++j)
            assert(ds64_noise_wave[p->offset+j] >= -127);
    }
    assert(voices == DS64_BIT(DS64_VOICE_COUNT) - 1);
    for (int i = -127; i <= 127; ++i)
        assert(ds64_unpack[i+127] == i * fabsf((float)i) / (127.f * 127.f));
}

static void voices(void)
{
    Ds64 d;
    float a[8192], b[8192];
    ds64_init(&d, 48000, 1);
    for (unsigned i = 0; i < DS64_VOICE_COUNT; ++i) {
        ds64_reset(&d);
        ds64_hit(&d, DS64_BIT(i));
        ds64_render(&d, a, NULL, 8192);
        ds64_reset(&d);
        ds64_hit(&d, DS64_BIT(i));
        for (unsigned j = 0; j < 8192; j += 64)
            ds64_render(&d, b + j, NULL, 64);
        float peak = 0;
        for (unsigned j = 0; j < 8192; ++j) {
            assert(isfinite(a[j]) && a[j] == b[j]);
            peak = fmaxf(peak, fabsf(a[j]));
        }
        assert(peak > 0.001f && peak < 1.0f);
    }
    ds64_balance(&d, 0);
    assert(d.gain[DS64_KICK] == 0.6f && d.gain[DS64_HAT] == 0);
    ds64_balance(&d, 1);
    assert(d.gain[DS64_SNARE] == 0 && d.gain[DS64_COW] == 1.25f);
}

static void stereo(void)
{
    float mid[4000], side[4000], mono[4000];
    Ds64 d;
    ds64_init(&d, 48000, 42);
    const uint32_t right = DS64_BIT(DS64_MID) | DS64_BIT(DS64_RIM) | DS64_BIT(DS64_RIDE) |
                           DS64_BIT(DS64_CLAP) | DS64_BIT(DS64_CLAVE) | DS64_BIT(DS64_BELL) |
                           DS64_BIT(DS64_LOW_BELL) | DS64_BIT(DS64_SHAKER) | DS64_BIT(DS64_BRUSH);
    for (unsigned i = 0; i < DS64_VOICE_COUNT; ++i) {
        ds64_reset(&d);
        ds64_hit(&d, DS64_BIT(i));
        Ds64 copy = d;
        ds64_render(&d, mid, side, 4000);
        ds64_render(&copy, mono, NULL, 4000);
        assert(!memcmp(mid, mono, sizeof(mid)));
        for (unsigned j = 0; j < 4000; ++j) {
            if (i == DS64_KICK)
                assert(fabsf(side[j]) <= .04f * fabsf(mid[j]));
            else
                assert(mid[j] == ((DS64_BIT(i) & right) ? -side[j] : side[j]));
        }
    }
    const unsigned choke[][2] = {
        {DS64_OPEN, DS64_HAT}, {DS64_RIDE, DS64_OPEN}, {DS64_LOW, DS64_TOM},
        {DS64_TOM, DS64_LOW}, {DS64_SNARE, DS64_SNARE}
    };
    for (unsigned i = 0; i < sizeof(choke) / sizeof(*choke); ++i) {
        ds64_reset(&d);
        ds64_hit(&d, DS64_BIT(choke[i][0]));
        ds64_render(&d, mid, NULL, 1920);
        ds64_hit(&d, DS64_BIT(choke[i][1]));
        ds64_render(&d, mid, side, 4000);
        ds64_reset(&d);
        ds64_hit(&d, DS64_BIT(choke[i][1]));
        ds64_render(&d, mono, NULL, 4000);
        assert(!memcmp(mono, mid, sizeof(mono)));
    }
}

static void fills(void)
{
    for (unsigned id = 0; id < 64; ++id) {
        unsigned intro = 0, count = 0;
        for (unsigned tick = 0; tick < 96; ++tick) {
            intro += !!ds64_intro(id, tick);
            count += !!ds64_fill(id, 0, tick);
            assert(ds64_fill(id, 0, tick) == ds64_fill(id, 2, tick));
            assert(ds64_fill(id, 1, tick) == ds64_fill(id, 3, tick));
        }
        assert(intro == 6 && count >= 8);
        assert(ds64_fill(id, 0, 0) && !ds64_fill(id, 0, 96));
    }
    assert(!ds64_intro(64, 0) && !ds64_fill(64, 1, 0));
    assert(ds64_intro(24, 52) == DS64_BIT(DS64_SNARE) && !ds64_intro(24, 50));
    assert(ds64_intro(40, 50) == DS64_BIT(DS64_SNARE) && !ds64_intro(40, 52));
    assert(ds64_fill(36, 1, 74) == DS64_BIT(DS64_LOW));
    assert(ds64_fill(36, 0, 56) == DS64_BIT(DS64_HIGH));
    assert(ds64_fill(41, 0, 30) == DS64_BIT(DS64_TOM) && !ds64_fill(41, 1, 30));
}

static void scan(Tr66Controls *c, Tr66Sequencer *s, Tr66Input *i, int side, int track, bool fn)
{
    i->side = side;
    i->track = track;
    i->fn = fn;
    for (unsigned n = 0; n < 4; ++n)
        assert(!tr66_controls_scan(c, s, *i));
    i->side = i->track = TR66_KEY_NONE;
    i->fn = false;
    for (unsigned n = 0; n < 4; ++n)
        assert(!tr66_controls_scan(c, s, *i));
}

static void controls(void)
{
    Tr66Sequencer s;
    Tr66Controls c;
    Tr66Input i = {.fader = {2345, 2048, 0, 0}};
    tr66_seq_init(&s, 48000, 1);
    tr66_controls_init(&c);
    assert(c.volume == 15);
    scan(&c, &s, &i, TR66_KEY_UP, 0, false);
    assert(c.volume == 15);
    scan(&c, &s, &i, TR66_KEY_DOWN, 0, false);
    assert(c.volume == 14);
    scan(&c, &s, &i, TR66_KEY_B, 0, false);
    assert(s.next_engine == ENGINE_MP7);
    unsigned tempo = s.increment;
    scan(&c, &s, &i, TR66_KEY_B, 0, false);
    assert(s.next_engine == ENGINE_DS64 && s.next_ds64_pattern == 1 && c.volume == 14);
    scan(&c, &s, &i, TR66_KEY_B, 0, false);
    for (unsigned id = 0; id < 64; ++id) {
        i.fader[2] = 256 + 512 * ((id / 4) % 8);
        i.fader[3] = id < 32 ? 0 : 4095;
        scan(&c, &s, &i, 0, TR66_KEY_T1 + id % 4, false);
        assert(s.next_engine == ENGINE_DS64 && s.next_ds64_pattern == id);
        assert(s.increment == tempo);
        unsigned shift = (id % 4) * 2;
        assert(((sp66_controls_leds(&c, &s, 0) >> shift) & 3) == 3);
        assert(((sp66_controls_leds(&c, &s, 900) >> shift) & 3) ==
               (ds64_observed(id) ? 3u : 0u));
    }
    scan(&c, &s, &i, 0, 0, true);
    assert(s.intro_armed);
    scan(&c, &s, &i, 0, 0, true);
    assert(!s.intro_armed);
    scan(&c, &s, &i, TR66_KEY_A, 0, true);
    assert(!s.intro_armed && s.next_engine == ENGINE_DS64);
    scan(&c, &s, &i, TR66_KEY_A, 0, false);
    assert(s.next_engine == ENGINE_MP7);
    scan(&c, &s, &i, TR66_KEY_A, 0, false);
    assert(s.next_engine == ENGINE_TR66 && s.increment == tempo);
    scan(&c, &s, &i, TR66_KEY_B, 0, false);
    scan(&c, &s, &i, TR66_KEY_B, 0, false);
    assert(s.next_ds64_pattern == 63);
    i.fn = true;
    for (unsigned j = 1; j < 180; ++j)
        assert(!tr66_controls_scan(&c, &s, i));
    assert(tr66_controls_scan(&c, &s, i));
    i.fn = false;
    assert(!tr66_controls_scan(&c, &s, i) && !s.intro_armed);
    tr66_controls_init(&c);
    assert(c.volume == 15);
}

static unsigned now;
static void midi(Tr66Sequencer *s, int status, unsigned pos)
{
    tr66_seq_midi_event(s, (Tr66MidiEvent){.status = status, .position = pos}, now += 21);
}

static void clocks(Tr66Sequencer *s, unsigned count)
{
    for (unsigned i = 0; i < count; ++i)
        midi(s, TR66_MIDI_CLOCK, 0);
}

static void transport(void)
{
    Tr66Sequencer s;
    tr66_seq_init(&s, 48000, 1);
    assert(!sp66_seq_drumstar(&s, 64));
    assert(sp66_seq_drumstar(&s, 33));
    tr66_seq_fill(&s);
    midi(&s, TR66_MIDI_START, 0);
    clocks(&s, 96);
    assert(s.intro && s.tick == 95 && !s.intro_armed);
    clocks(&s, 1);
    assert(!s.intro && s.bar == 0 && s.tick == 0);
    tr66_seq_fill(&s);
    clocks(&s, 96);
    assert(s.bar == 1 && s.fill && !s.fill_pending);
    assert(ds64_fill(33, 1, 26) == DS64_BIT(DS64_TOM));
    clocks(&s, 96);
    assert(!s.fill && s.bar == 2);
    tr66_seq_fill(&s);
    sp66_seq_minipops(&s, 1);
    assert(!s.fill_pending);
    clocks(&s, 96);
    assert(s.engine == ENGINE_MP7 && s.tick == 0 && s.midi_follow);
    unsigned duration = s.bar_ticks;
    sp66_seq_drumstar(&s, 47);
    clocks(&s, duration);
    assert(s.engine == ENGINE_DS64 && s.bar == 0 && s.tick == 0);
    midi(&s, TR66_MIDI_STOP, 0);
    tr66_seq_fill(&s);
    midi(&s, TR66_MIDI_POSITION, 17);
    midi(&s, TR66_MIDI_CONTINUE, 0);
    clocks(&s, 1);
    assert(s.tick == 6 && s.bar == 1 && !s.intro && !s.intro_armed);
    midi(&s, TR66_MIDI_STOP, 0);
    midi(&s, TR66_MIDI_CONTINUE, 0);
    clocks(&s, 1);
    assert(s.tick == 7 && s.bar == 1);
    midi(&s, TR66_MIDI_STOP, 0);
    tr66_seq_fill(&s);
    midi(&s, TR66_MIDI_CONTINUE, 0);
    clocks(&s, 1);
    assert(!s.tick && s.intro && !s.intro_armed);
    tr66_seq_midi_poll(&s, now += 500);
    assert(!s.running && !s.midi_clock_seen);
    tr66_seq_midi_disconnect(&s);
    tr66_seq_tempo(&s, 120000);
    tr66_seq_start(&s);
    float block[64];
    for (unsigned j = 0; j < 1500; ++j)
        tr66_seq_render(&s, block, 64);
    sp66_seq_drumstar(&s, 5);
    tr66_seq_render(&s, block, 1);
    assert(s.bar == 1 && !s.tick && s.frame == 96001 && s.ds64_pattern == 5);
}

int main(void)
{
    bank();
    voices();
    stereo();
    fills();
    controls();
    transport();
    puts("Drumstar synthesis, controls and clock tests passed");
    return 0;
}
