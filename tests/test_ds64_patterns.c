#include "ds64_patterns.h"

#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

static void panel(void)
{
    static const char *const name[] = {
        "waltz", "tango", "march", "swing-fox", "boogie", "swing-rock",
        "slow-rock", "blues-rock", "funk", "16-beat", "disco",
        "beguine-rhumba", "cha-cha", "latin", "bossa-nova", "samba"
    };
    /* One bit per observed variation, from T1 to T4. */
    static const unsigned observed[] = {
        2, 2, 2, 2, 3, 2, 15, 15, 15, 15, 15, 7, 9, 15, 14, 15
    };
    static uint32_t grid[64][4][96];
    const uint32_t voices = DS64_BIT(DS64_VOICE_COUNT) - 1;
    const uint32_t flags = DS64_KICK_ACCENT | DS64_SNARE_SOFT | DS64_HAT_SOFT | DS64_SHAKER_SOFT;
    unsigned count = 0;
    uint32_t used = 0;
    assert(DS64_PATTERN_COUNT == 64);
    for (unsigned id = 0; id < 64; ++id) {
        unsigned row = id / 4, var = id % 4;
        char expected[32];
        snprintf(expected, sizeof(expected), "%s-%u", name[row], var + 1);
        assert(strcmp(expected, ds64_names[id]) == 0);
        assert(ds64_observed(id) == !!(observed[row] & (1u << var)));
        assert(ds64_ticks(id) == 96);
        count += ds64_observed(id);
        for (unsigned b = 0; b < 4; ++b) {
            assert(ds64_events(id, b, 0) && !ds64_events(id, b, 96));
            for (unsigned t = 0; t < 96; ++t) {
                uint32_t hit = ds64_events(id, b, t);
                grid[id][b][t] = hit;
                used |= hit;
                assert(hit == ds64_events(id, b + 4, t));
                assert(!(hit & ~(voices | flags)));
                if (hit & DS64_KICK_ACCENT) assert(hit & DS64_BIT(DS64_KICK));
                if (hit & DS64_SNARE_SOFT) assert(hit & DS64_BIT(DS64_SNARE));
                if (hit & DS64_HAT_SOFT) assert(hit & DS64_BIT(DS64_HAT));
                if (hit & DS64_SHAKER_SOFT) assert(hit & DS64_BIT(DS64_SHAKER));
                uint32_t exclusive = hit & (DS64_BIT(DS64_HAT) | DS64_BIT(DS64_OPEN) |
                                            DS64_BIT(DS64_RIDE));
                assert(!(exclusive & (exclusive - 1)));
            }
        }
        for (unsigned j = 0; j < id; ++j)
            assert(memcmp(grid[j], grid[id], sizeof(grid[id])) != 0);
    }
    assert(count == 43);
    /* The upper tom only appears in fills. */
    assert((used & voices) == (voices ^ DS64_BIT(DS64_TOM)));
    assert(!ds64_observed(64) && !ds64_ticks(UINT_MAX) && !ds64_events(64, 0, 0));
}

static void details(void)
{
    const unsigned snare = DS64_BIT(DS64_SNARE);
    for (unsigned t = 0; t < 96; ++t) {
        /* Waltz has six evenly spaced strokes across four clock beats. */
        assert(!!ds64_events(1, 0, t) == (t % 16 == 0));
        /* The ride in Swing Fox swings on the last third of alternate beats. */
        assert(!!ds64_events(13, 0, t) == (t % 24 == 0 || t % 48 == 40));
        /* Disco 2 adds a clap on 2 and 4 only. */
        uint32_t extra = ds64_events(40, 0, t) ^ ds64_events(41, 0, t);
        assert(extra == (t % 48 == 24 ? DS64_BIT(DS64_CLAP) : 0));
        if (t >= 84) {
            assert(!!(ds64_events(1, 3, t) & snare) == !(t % 2));
            assert(!!(ds64_events(5, 1, t) & snare) == !(t % 2));
            assert(!!(ds64_events(9, 1, t) & snare) == !(t % 2));
        }
    }
    assert(!ds64_events(1, 0, 60) && (ds64_events(1, 1, 60) & snare));
    assert(ds64_events(32, 0, 6) == DS64_BIT(DS64_KICK) && !ds64_events(32, 1, 6));
    assert(!ds64_events(32, 0, 18) && ds64_events(32, 1, 18) == DS64_BIT(DS64_KICK));
    assert(ds64_events(51, 0, 12) & DS64_BIT(DS64_BELL));
    assert(ds64_events(53, 1, 12) & DS64_BIT(DS64_LOW_BELL));
    assert(ds64_events(59, 1, 0) & DS64_BIT(DS64_LOW_BELL));
}

int main(void)
{
    panel();
    details();
    puts("All 64 Drumstar variations, timing and provenance passed");
    return 0;
}
