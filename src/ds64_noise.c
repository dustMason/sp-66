#include "ds64_noise.h"

#include <math.h>
#include <string.h>

typedef struct { float hz, sine, cosine; } Mode;
typedef struct { uint16_t at; float amp; } Knot;
typedef struct {
    const Mode *modes;
    const Knot *env;
    const float *fir;
    unsigned mode_count, knot_count;
} Group;

enum { TAPS = 25, TILE = 128 };

typedef struct {
    unsigned bit, offset, frames, seed;
    const Group *groups;
    unsigned group_count;
    float peak, quiet;
} Patch;

/* Two groups color the same noise with different spectra and envelopes. */
#include "ds64_noise.inc"

typedef struct { float w, a, b; } Osc;
static int8_t wave[DS64_FRAMES];
static float unpack[255];

static bool prepare(bool (*service)(void), const Patch *p)
{
    static Osc osc[DS64_MAX_MODES];
    static float band[TILE], mix[TILE], random[TILE+TAPS-1];
    unsigned m = 0;
    uint32_t seed = p->seed;
    memset(random, 0, sizeof(random));
    for (unsigned g = 0; g < p->group_count; ++g) {
        const Group *group = p->groups + g;
        for (unsigned j = 0; j < group->mode_count; ++j) {
            Mode a = group->modes[j];
            float w = a.hz * (6.28318531f / 48000.f), c = cosf(w);
            osc[m++] = (Osc){ 2.f*c, a.cosine, a.cosine*c - a.sine*sinf(w) };
        }
    }
    for (unsigned start = 0; start < p->frames; start += TILE) {
        if (service && start % (8 * TILE) == 0 && !service())
            return false;
        m = 0;
        memset(mix, 0, sizeof(mix));
        for (unsigned i = 0; i < TILE; ++i) {
            seed = 1664525u * seed + 1013904223u;
            random[i + TAPS - 1] = (float)(seed >> 8) * (1.f / 8388608.f) - 1.f;
        }
        for (unsigned g = 0; g < p->group_count; ++g) {
            const Group *group = p->groups + g;
            const Knot *k = group->env;
            if (start >= k[group->knot_count-1].at) {
                m += group->mode_count;
                continue;
            }
            memset(band, 0, sizeof(band));
            for (unsigned j = 0; j < group->mode_count; ++j, ++m) {
                float w = osc[m].w, a = osc[m].a, b = osc[m].b;
                for (unsigned t = 0; t < TILE; t += 2) {
                    band[t] += a;
                    b = w*a - b;
                    band[t+1] += b;
                    a = w*b - a;
                }
                osc[m].a = a;
                osc[m].b = b;
            }
            if (group->fir) {
                /* Symmetric FIR. */
                for (unsigned i = 0; i < TILE; ++i) {
                    float y = group->fir[TAPS/2] * random[i+TAPS/2];
                    for (unsigned j = 0; j < TAPS/2; ++j)
                        y += group->fir[j] * (random[i+j] + random[i+TAPS-1-j]);
                    band[i] = y;
                }
            }
            for (unsigned j = 1; j < group->knot_count; ++j) {
                unsigned lo = k[j-1].at > start ? k[j-1].at : start;
                unsigned hi = k[j].at < start+TILE ? k[j].at : start+TILE;
                if (lo >= hi) continue;
                float d = (k[j].amp-k[j-1].amp) / (k[j].at-k[j-1].at);
                float a = k[j-1].amp + d*(lo-k[j-1].at);
                for (unsigned i = lo-start; i < hi-start; ++i) {
                    mix[i] += a*band[i];
                    a += d;
                }
            }
        }
        memcpy(random, random + TILE, (TAPS - 1) * sizeof(float));
        /* Square-root companding preserves quiet tails in one byte/frame. */
        for (unsigned i = 0; i < TILE && start+i < p->frames; ++i) {
            int q = (int)(127.f * sqrtf(fabsf(mix[i])/p->peak) + .5f);
            if (q > 127) q = 127;
            wave[p->offset+start+i] = mix[i] >= 0.f ? q : -q;
        }
    }
    return true;
}

bool ds64_noise_prepare(bool (*service)(void))
{
    static bool ready;
    if (ready) return true;
    for (int i = -127; i <= 127; ++i)
        unpack[i+127] = i*fabsf((float)i) / (127.f*127.f);
    for (unsigned i = 0; i < DS64_NOISE_COUNT; ++i)
        if (!prepare(service, &patches[i]))
            return false;
    ready = true;
    return true;
}

void ds64_noise_reset(Ds64Noise *n)
{
    memset(n->voice, 0, sizeof(n->voice));
}

void ds64_noise_init(Ds64Noise *n, float rate, uint32_t seed)
{
    (void)seed; /* The hardware restarts each hit in phase. */
    ds64_noise_prepare(NULL);
    ds64_noise_reset(n);
    n->step = (uint32_t)(65536.f * (48000.f / rate) + .5f);
}

void ds64_noise_hit(Ds64Noise *n, uint32_t mask, const float *gains)
{
    const unsigned cymbals = DS64_BIT(DS64_HAT)|DS64_BIT(DS64_OPEN)|DS64_BIT(DS64_RIDE);
    for (unsigned i = 0; i < DS64_NOISE_COUNT; ++i) {
        const Patch *p = patches+i;
        unsigned v = p->bit;
        Ds64NoiseVoice *a = n->voice+i;
        if ((mask & cymbals) && (DS64_BIT(v) & cymbals)) a->gain = 0.f;
        if (!(mask & DS64_BIT(v))) continue;
        int quiet = (v == DS64_HAT && (mask & DS64_HAT_SOFT)) ||
                    (v == DS64_SNARE && (mask & DS64_SNARE_SOFT)) ||
                    (v == DS64_SHAKER && (mask & DS64_SHAKER_SOFT));
        a->pos = 0;
        a->gain = gains[v] * p->peak * (quiet ? p->quiet : 1.f);
        if (v == DS64_SNARE && (mask & DS64_KICK_ACCENT))
            a->gain *= .957f;
    }
}

void ds64_noise_render(Ds64Noise *n, float *l, float *r, size_t frames)
{
    for (unsigned i = 0; i < DS64_NOISE_COUNT; ++i) {
        Ds64NoiseVoice *v = n->voice+i;
        float gain = v->gain;
        if (!gain) continue;
        uint32_t pos = v->pos, end = patches[i].frames << 16;
        unsigned bit = patches[i].bit;
        bool right = bit == DS64_SHAKER || bit == DS64_BRUSH || bit == DS64_RIDE || bit == DS64_CLAP;
        float *output = right ? r : l;
        const int8_t *a = wave + patches[i].offset;
        for (size_t j = 0; j < frames && pos < end; ++j, pos += n->step)
            output[j] += gain * unpack[127 + a[pos >> 16]];
        v->pos = pos;
        if (pos >= end) v->gain = 0.f;
    }
}
