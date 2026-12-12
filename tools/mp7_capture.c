/* Host-only unscaled renders for recording comparisons. */
#include "sequencer.h"

void mp7_capture(uint32_t patterns, unsigned tempo, uint32_t seed,
                 float balance, const float *extras, float *dst, size_t frames)
{
    Tr66Sequencer seq;
    tr66_seq_init(&seq, 48000, seed);
    mp7_levels(&seq.mini, balance, extras);
    sp66_seq_minipops(&seq, patterns);
    tr66_seq_tempo(&seq, tempo);
    tr66_seq_start(&seq);
    tr66_seq_render(&seq, dst, frames);
}

void mp7_capture_hit(uint32_t mask, uint32_t seed, float *dst, size_t frames)
{
    Mp7 m;
    mp7_init(&m, 48000, seed);
    mp7_hit(&m, mask);
    mp7_render(&m, dst, frames);
}
