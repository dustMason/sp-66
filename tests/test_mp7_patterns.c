#include "mp7_patterns.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Score fixtures in played time, independent of the counter wiring.
 * Hex digits are offsets 0..15 in a bar. Slash separates unlike bars. */
#define K MP7_KICK
#define C MP7_CONGA
#define L MP7_BONGO_LOW
#define U MP7_BONGO_HIGH
#define V MP7_CLAVE
#define R MP7_RIM
#define B MP7_COWBELL
#define S MP7_SNARE
#define D MP7_SNARE2
#define Y MP7_CYMBAL
#define Z MP7_CYMBAL2
#define H MP7_MARACAS

static const struct {
    const char *name;
    unsigned ticks, step;
    const char *part[MP7_VOICE_COUNT];
} scores[] = {
    {"waltz", 72, 6, {[K]="0", [Y]="0", [D]="48"}},
    {"samba", 96, 6, {[K]="08", [H]="02468ace", [B]="048ae/26ac", [C]="c"}},
    {"mambo", 96, 6, {[K]="068c", [H]="02468ace", [B]="048c", [C]="ce"}},
    {"rumba", 96, 6, {[K]="08c", [H]="023468ace", [L]="068", [U]="4a", [V]="06c/48", [C]="ce"}},
    {"tango", 96, 6, {[K]="048c", [H]="048c", [D]="e", [Y]="e"}},
    {"bossa-nova", 96, 6, {[K]="068e", [H]="02468ace", [R]="06c/4a"}},
    {"rock-1", 96, 6, {[K]="068e", [H]="02468ace", [S]="4c"}},
    {"rock-3", 96, 6, {[K]="068ae", [H]="02468ace", [S]="4c", [D]="79"}},
    {"march-2-4", 96, 8, {[K]="06", [D]="39"}},
    {"swing", 96, 6, {[K]="048c", [D]="4c", [Z]="0478cf"}},
    {"jazz-waltz", 72, 6, {[K]="0", [Y]="0", [D]="248"}},
    {"meringue", 96, 6, {[K]="068", [H]="02468ace", [B]="068/0268", [C]="c"}},
    {"cha-cha", 96, 6, {[K]="068c", [H]="02468ace", [B]="048ac/0248ac", [C]="ce"}},
    {"beguine", 96, 6, {[K]="08c", [H]="0268ace", [Y]="2", [L]="08c", [U]="26ae", [C]="ce"}},
    {"habanera", 96, 6, {[K]="068c", [H]="068c", [Y]="0"}},
    {"slow-rock", 96, 8, {[K]="056b", [H]="0123456789ab", [R]="39"}},
    {"rock-2", 96, 6, {[K]="068e", [H]="02468ace", [S]="4a"}},
    {"rock-4", 96, 6, {[K]="08ce", [H]="02468ace", [S]="4a", [D]="7e"}},
    {"march-6-8", 96, 8, {[K]="0369", [Z]="0235689b"}},
    {"latin-swing", 96, 6, {[K]="08c", [U]="4", [C]="cf", [Z]="0478cf"}}
};

static void put(uint32_t *events, uint32_t mask, unsigned step, const char *part, unsigned bar)
{
    static const char digits[] = "0123456789abcdef";
    if (!part)
        return;
    const char *slash = strchr(part, '/');
    if ((bar & 1u) && slash)
        part = slash + 1;
    for (; *part && *part != '/'; ++part) {
        const char *at = strchr(digits, *part);
        assert(at);
        unsigned tick = (unsigned)(at - digits) * step;
        assert(tick < 96);
        events[tick] |= mask;
    }
}

static void score(unsigned p, unsigned bar)
{
    const unsigned ticks = scores[p].ticks, step = scores[p].step;
    uint32_t want[96] = {0};
    for (unsigned v = 0; v < MP7_VOICE_COUNT; ++v)
        put(want, MP7_BIT(v), step, scores[p].part[v], bar);
    want[ticks - 24] |= MP7_BIT(MP7_QUIJADA);
    const uint32_t guiro = MP7_GUIRO_HOLD | MP7_BIT(MP7_GUIRO);
    const uint32_t scrape = MP7_GUIRO_HOLD | MP7_BIT(MP7_GUIRO_SHORT);
    if (ticks == 72) {
        put(want, MP7_BIT(MP7_TAMBOURINE), 6, "02468a", 0);
        put(want, guiro, 6, "04", 0);
        put(want, scrape, 6, "8a", 0);
    } else if (step == 6) {
        put(want, MP7_BIT(MP7_TAMBOURINE), 6, "02468ace", 0);
        put(want, guiro, 6, "08", 0);
        put(want, scrape, 6, "46ce", 0);
    } else {
        put(want, MP7_BIT(MP7_TAMBOURINE), 8, "0235689b", 0);
        put(want, guiro, 8, "06", 0);
        put(want, scrape, 8, "39", 0);
    }
    if (p == MP7_RUMBA)
        want[18] |= MP7_HAT_ACCENT;
    if (p == MP7_SLOW_ROCK)
        put(want, MP7_HAT_ACCENT, 8, "147a", 0);
    for (unsigned t = 0; t < ticks; ++t) {
        if (want[t] & MP7_BIT(MP7_GUIRO))
            want[t + (step == 6 ? 15 : 16)] |= MP7_GUIRO_OFF;
        if (want[t] & MP7_BIT(MP7_GUIRO_SHORT))
            want[t + (step == 6 ? 3 : 4)] |= MP7_GUIRO_OFF;
        uint32_t got = mp7_events(p, bar, t);
        if (got != want[t])
            fprintf(stderr, "%s bar %u tick %u expected %lx, got %lx\n",
                    mp7_names[p], bar, t, (unsigned long)want[t], (unsigned long)got);
        assert(got == want[t]);
    }
    assert(mp7_events(p, bar, ticks) == 0);
}

static void layers(void)
{
    const unsigned a = MP7_ROCK_1, b = MP7_BOSSA_NOVA;
    for (unsigned t = 0; t < 192; ++t) {
        unsigned bar = t / 96, tick = t % 96;
        assert(mp7_layer_events((1u << a) | (1u << b), bar, tick) ==
               (mp7_events(a, bar, tick) | mp7_events(b, bar, tick)));
    }
    /* Check Beguine's bongos under Slow Rock's clock against the live mix. */
    uint32_t mix = (1u << MP7_BEGUINE) | (1u << MP7_SLOW_ROCK);
    uint32_t want[96] = {0}, mask = MP7_BIT(K) | MP7_BIT(C) | MP7_BIT(L) | MP7_BIT(U) | MP7_BIT(R);
    put(want, MP7_BIT(K), 8, "0569b", 0);
    put(want, MP7_BIT(C), 8, "9b", 0);
    put(want, MP7_BIT(L), 8, "069", 0);
    put(want, MP7_BIT(U), 8, "258b", 0);
    put(want, MP7_BIT(R), 8, "39", 0);
    for (unsigned t = 0; t < 96; ++t)
        assert((mp7_layer_events(mix, 0, t) & mask) == want[t]);
    mix |= (1u << MP7_JAZZ_WALTZ);
    assert(mp7_layer_ticks(mix) == 72);
    assert(mp7_layer_events(mix, 0, 8) & MP7_HAT_ACCENT);
    assert(mp7_layer_events(mix, 0, 24) & MP7_BIT(D));
    assert(mp7_layer_events(mix, 0, 48) & MP7_BIT(MP7_QUIJADA));
    assert(mp7_layer_events(mix, 0, 72) == 0);
}

int main(void)
{
    assert(sizeof(scores) / sizeof(scores[0]) == MP7_PATTERN_COUNT);
    for (unsigned p = 0; p < MP7_PATTERN_COUNT; ++p) {
        assert(strcmp(scores[p].name, mp7_names[p]) == 0);
        assert(scores[p].ticks == mp7_ticks(p));
        for (unsigned bar = 0; bar < 4; ++bar)
            score(p, bar);
    }
    layers();
    assert(!mp7_ticks(MP7_PATTERN_COUNT));
    assert(!mp7_events(MP7_PATTERN_COUNT, 0, 0));
    assert(!mp7_layer_events(0, 0, 0));
    assert(!mp7_layer_events(UINT32_MAX, 0, 0));
    puts("Mini Pops 7 rhythm tests passed");
    return 0;
}
