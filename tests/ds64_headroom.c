/* Optional full-volume sweep, including each fill on both bar parities. */
#include <assert.h>
#include <math.h>
#include <stdio.h>

#include "sequencer.h"

enum { RATE = 48000, BLOCK = 64 };

static unsigned sweep(unsigned id, unsigned bpm, float balance, float peak[3])
{
    Tr66Sequencer seq;
    float mid[BLOCK], side[BLOCK];
    unsigned bar_frames = RATE * 240 / bpm;
    assert(bar_frames % BLOCK == 0);
    tr66_seq_init(&seq, RATE, 14293);
    sp66_seq_drumstar(&seq, id);
    tr66_seq_tempo(&seq, bpm * 1000);
    ds64_balance(&seq.star, balance);
    tr66_seq_fill(&seq);
    tr66_seq_start(&seq);
    for (unsigned bar = 0; bar < 7; ++bar) {
        if (bar >= 5)
            tr66_seq_fill(&seq);
        for (unsigned n = 0; n < bar_frames; n += BLOCK) {
            sp66_seq_render(&seq, mid, side, BLOCK);
            assert(seq.intro == (bar == 0) && seq.fill == (bar >= 5));
            for (unsigned i = 0; i < BLOCK; ++i) {
                const float lane[] = {mid[i], mid[i] + side[i], mid[i] - side[i]};
                for (unsigned ch = 0; ch < 3; ++ch) {
                    float value = fabsf(lane[ch] * tr66_line_gain);
                    assert(isfinite(value) && value < 1.f);
                    if (value > peak[ch])
                        peak[ch] = value;
                }
            }
        }
    }
    return 7 * bar_frames;
}

int main(void)
{
    const unsigned bpm[] = {50, 120, 200};
    float peak[3] = {0};
    unsigned long long frames = 0;
    for (unsigned id = 0; id < DS64_PATTERN_COUNT; ++id)
        for (unsigned t = 0; t < 3; ++t)
            for (unsigned b = 0; b < 3; ++b)
                frames += sweep(id, bpm[t], b * 0.5f, peak);
    printf("%llu frames, peak mono %.6f, left %.6f, right %.6f\n",
           frames, peak[0], peak[1], peak[2]);
    return 0;
}
