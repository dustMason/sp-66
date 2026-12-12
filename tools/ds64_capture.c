/* Host-only access to the same generated sounds and transport as the SP-1. */
#include "sequencer.h"

void ds64_capture_hit(uint32_t mask, float *dst, size_t frames)
{
    Ds64 d;
    ds64_init(&d, 48000, 14293);
    ds64_hit(&d, mask);
    ds64_render(&d, dst, NULL, frames);
}

void ds64_capture_pair(unsigned id, unsigned tempo, float balance, int fill_bar,
                       float *mid, float *side, size_t frames)
{
    Tr66Sequencer seq;
    tr66_seq_init(&seq, 48000, 14293);
    sp66_seq_drumstar(&seq, id);
    tr66_seq_tempo(&seq, tempo);
    ds64_balance(&seq.star, balance);
    if (fill_bar == 0)
        tr66_seq_fill(&seq);
    tr66_seq_start(&seq);
    if (fill_bar > 0) {
        /* Queue halfway through the preceding bar. */
        size_t n = ((uint64_t)fill_bar * 96 - 48) * seq.period / seq.increment;
        if (n < frames) {
            sp66_seq_render(&seq, mid, side, n);
            mid += n;
            if (side)
                side += n;
            frames -= n;
            tr66_seq_fill(&seq);
        }
    }
    sp66_seq_render(&seq, mid, side, frames);
}
