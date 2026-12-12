#include "ds64_tone.h"

#include <math.h>
#include <string.h>

/* One oscillator with an independent Gaussian rise and fall. */
typedef struct {
    float hz, center_ms, rise_ms, fall_ms, cosine, sine;
} Partial;

typedef struct {
    unsigned voice, first, count, offset, frames;
} Patch;

#include "ds64_tone.inc"

enum { RATE = 36000, TILE = 128, SIGMA = 32, ENV = 5 * SIGMA };
static int16_t wave[WAVE_FRAMES];

/* Phase restarts every tile to bound drift. A tile also keeps the accumulator
 * small enough to fit alongside the generated sounds on the nRF52840. */
static bool prepare(bool (*service)(void), const Patch *p, const float *env)
{
    static float mix[TILE];
    for (unsigned start = 0; start < p->frames; start += TILE) {
        if (service && start % (8 * TILE) == 0 && !service())
            return false;
        unsigned end = start + TILE < p->frames ? start + TILE : p->frames;
        memset(mix, 0, sizeof(mix));
        for (unsigned j = p->first; j < p->first + p->count; ++j) {
            const Partial *m = &partials[j];
            float center = m->center_ms * (RATE / 1000);
            float rise = m->rise_ms * (RATE / 1000);
            float fall = m->fall_ms * (RATE / 1000);
            if (center - 5.f * rise >= end || center + 5.f * fall < start)
                continue;
            float phase = m->hz * (6.283185307f / RATE);
            float c = cosf(phase), s = sinf(phase);
            float u = cosf(phase * start), v = sinf(phase * start);
            float a = m->cosine * u + m->sine * v;
            float b = m->sine * u - m->cosine * v;
            float up = SIGMA / rise, down = SIGMA / fall;
            for (unsigned i = start; i < end; ++i) {
                float z = i < center ? (center - i) * up : (i - center) * down;
                if (z < ENV) {
                    unsigned k = (unsigned)z;
                    float g = env[k] + (z - k) * (env[k+1] - env[k]);
                    mix[i-start] += a * g;
                }
                float next = a * c + b * s;
                b = b * c - a * s;
                a = next;
            }
        }
        for (unsigned i = start; i < end; ++i) {
            float y = mix[i-start];
            if (y > 1.f) y = 1.f;
            if (y < -1.f) y = -1.f;
            wave[p->offset + i] = (int16_t)(y * 32767.f);
        }
    }
    /* The extra, zero-initialized frame makes the last interpolation valid. */
    return true;
}

bool ds64_tone_prepare(bool (*service)(void))
{
    static bool ready;
    static float env[ENV+1];
    if (ready) return true;
    for (unsigned i = 0; i <= ENV; ++i) {
        float z = (float)i / SIGMA;
        env[i] = expf(-.5f * z * z);
    }
    for (unsigned i = 0; i < DS64_TONE_COUNT; ++i)
        if (patches[i].voice != DS64_TOM && !prepare(service, &patches[i], env))
            return false;
    ready = true;
    return true;
}

void ds64_tone_reset(Ds64Tone *t)
{
    memset(t->voice, 0, sizeof(t->voice));
}

void ds64_tone_init(Ds64Tone *t, float rate, uint32_t seed)
{
    (void)seed;
    ds64_tone_prepare(NULL);
    ds64_tone_reset(t);
    t->step = (uint32_t)(65536.f * (RATE / rate) + .5f);
}

void ds64_tone_hit(Ds64Tone *t, uint32_t mask, const float *gains)
{
    /* A pitch change restarts the tom. Don't leave the low tail ringing
     * under a high stroke during the Funk, Samba and Disco fills. */
    const unsigned toms = DS64_BIT(DS64_TOM) | DS64_BIT(DS64_LOW);
    for (unsigned i = 0; i < DS64_TONE_COUNT; ++i) {
        unsigned v = patches[i].voice;
        if ((mask & toms) && (DS64_BIT(v) & toms))
            t->voice[i].gain = 0.f;
        if (!(mask & DS64_BIT(v))) continue;
        float gain = gains[v];
        /* On the accented Disco backbeat the kick and snare both dip,
         * while the low tom in variation 4 is stronger. */
        if (v == DS64_KICK && (mask & DS64_KICK_ACCENT))
            gain *= (mask & DS64_BIT(DS64_SNARE)) ? 1.36f : 1.41f;
        if (v == DS64_LOW && (mask & DS64_KICK_ACCENT))
            gain *= 1.20f;
        t->voice[i].pos = 0;
        t->voice[i].gain = gain / 32767.f;
    }
}

void ds64_tone_render(Ds64Tone *t, float *l, float *r, size_t frames)
{
    for (unsigned i = 0; i < DS64_TONE_COUNT; ++i) {
        Ds64ToneVoice *v = &t->voice[i];
        if (!v->gain) continue;
        const Patch *p = &patches[i];
        const int16_t *w = wave + p->offset;
        uint32_t pos = v->pos, end = p->frames << 16;
        /* The fill tom uses the same low drum one octave higher. */
        uint32_t step = p->voice == DS64_TOM ? 2 * t->step : t->step;
        unsigned bit = p->voice;
        bool right = bit == DS64_MID || bit == DS64_BELL || bit == DS64_LOW_BELL ||
                     bit == DS64_RIM || bit == DS64_CLAVE;
        float *output = right ? r : l;
        for (size_t j = 0; j < frames && pos < end; ++j, pos += step) {
            unsigned k = pos >> 16;
            float frac = (pos & 65535u) * (1.f / 65536.f);
            float value = v->gain * (w[k] + frac * (w[k+1] - w[k]));
            if (bit == DS64_KICK) {
                l[j] += value * (.93f / 1.93f);
                r[j] += value * (1.f / 1.93f);
            } else {
                output[j] += value;
            }
        }
        v->pos = pos;
        if (pos >= end) v->gain = 0.f;
    }
}
