/* Desktop audition and trigger trace. Links the same C engine as firmware. */
#include "sequencer.h"

#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { RATE = 48000, BLOCK = 64 };

static enum Tr66PatternId pattern_id(const char *name, size_t length)
{
    for (unsigned i = 0; i <= TR66_PATTERN_COUNT; ++i)
        if (strlen(tr66_pattern_names[i]) == length &&
            memcmp(name, tr66_pattern_names[i], length) == 0)
            return (enum Tr66PatternId)i;
    return (enum Tr66PatternId)(TR66_PATTERN_COUNT + 1);
}

static bool parse_rhythms(const char *text, uint16_t *mask)
{
    *mask = 0;
    if (strcmp(text, "off") == 0)
        return true;
    for (;;) {
        const char *separator = strchr(text, '+');
        const size_t length = separator != NULL ? (size_t)(separator - text) : strlen(text);
        const enum Tr66PatternId id = pattern_id(text, length);
        if (id == TR66_OFF || id > TR66_RHYTHM_COUNT)
            return false;
        *mask |= TR66_RHYTHM_BIT(id);
        if (separator == NULL)
            return true;
        text = separator + 1;
    }
}

static bool parse_number(const char *input, long min, long max, unsigned *output)
{
    char *end;
    long value = strtol(input, &end, 10);
    if (end == input || *end != '\0' || value < min || value > max)
        return false;
    *output = (unsigned)value;
    return true;
}

static bool parse_tempo(const char *input, unsigned *bpm_milli)
{
    char *end;
    const double bpm = strtod(input, &end);
    if (end == input || *end != '\0' || !isfinite(bpm) || bpm < 50.0 || bpm > 200.0)
        return false;
    *bpm_milli = (unsigned)lround(bpm * 1000.0);
    return true;
}

static void le(FILE *stream, uint32_t value, unsigned bytes)
{
    for (unsigned i = 0; i < bytes; ++i)
        fputc((unsigned char)(value >> (8 * i)), stream);
}

static void wave_header(FILE *stream, uint32_t frames, unsigned channels)
{
    const unsigned bytes = 2 * channels;
    fputs("RIFF", stream);
    le(stream, 36 + bytes * frames, 4);
    fputs("WAVEfmt ", stream);
    le(stream, 16, 4);         /* PCM format chunk size */
    le(stream, 1, 2);          /* PCM */
    le(stream, channels, 2);
    le(stream, RATE, 4);
    le(stream, bytes * RATE, 4);
    le(stream, bytes, 2);
    le(stream, 16, 2);
    fputs("data", stream);
    le(stream, bytes * frames, 4);
}

static void write_sample(FILE *stream, float y)
{
    const float scaled = fmaxf(-1.f, fminf(1.f, y * tr66_line_gain));
    le(stream, (uint16_t)(int16_t)lrintf(32767.f * scaled), 2);
}

static void record_hit(void *context, uint64_t frame, Tr66TriggerMask voices)
{
    fprintf(context, "%" PRIu64 ",%" PRIu32 "\n", frame, voices);
}

static bool select_mini(Tr66Sequencer *seq, const char *names, const char *extras)
{
    float levels[MP7_EXTRAS] = {0};
    if (strcmp(extras, "off") != 0) {
        for (; *extras; ++extras) {
            switch (*extras) {
            case 'q': levels[MP7_Q] = 1; break;
            case 'g': levels[MP7_G] = 1; break;
            case 't': levels[MP7_T] = 1; break;
            default: return false;
            }
        }
    }
    mp7_levels(&seq->mini, 0.5f, levels);
    uint32_t mask = 0;
    for (;;) {
        size_t len = strcspn(names, "+");
        unsigned i = 0;
        while (i < MP7_PATTERN_COUNT &&
               (strlen(mp7_names[i]) != len || memcmp(mp7_names[i], names, len)))
            ++i;
        if (i == MP7_PATTERN_COUNT)
            return false;
        mask |= 1u << i;
        if (!names[len])
            return sp66_seq_minipops(seq, mask);
        names += len + 1;
    }
}

static int select_roland(Tr66Sequencer *seq, char **argv)
{
    uint16_t rhythms;
    if (!parse_rhythms(argv[2], &rhythms)) {
        fprintf(stderr, "Expected off or base rhythm names joined by +, such as waltz+mambo.\n");
        return 2;
    }
    Tr66Selection selection = {.variation = pattern_id(argv[3], strlen(argv[3]))};
    if (strcmp(argv[4], "a") == 0)
        selection.arrange = TR66_ARRANGE_A;
    else if (strcmp(argv[4], "auto") == 0)
        selection.arrange = TR66_ARRANGE_AUTO;
    else if (strcmp(argv[4], "b") == 0)
        selection.arrange = TR66_ARRANGE_B;
    else {
        fprintf(stderr, "Expected Arrange a, auto, or b.\n");
        return 2;
    }

    const char *balance_text = getenv("TR66_RENDER_BALANCE");
    if (balance_text != NULL) {
        char *end;
        float balance = strtof(balance_text, &end);
        if (end == balance_text || *end != '\0' || !isfinite(balance) ||
            balance < -1.0f || balance > 1.0f) {
            fprintf(stderr, "TR66_RENDER_BALANCE must be a number from -1 to 1.\n");
            return 2;
        }
        tr66_balance(&seq->synth, balance);
        seq->synth.balance = seq->synth.balance_target;
    }
    if (!tr66_seq_select_layers(seq, selection, rhythms)) {
        fprintf(stderr, "The requested rhythm/variation is unknown or still awaiting transcription.\n");
        return 2;
    }
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 7 && argc != 8) {
        fprintf(stderr, "Usage: %s out.wav rhythm[+rhythm...] variation a|auto|b bpm bars [events.csv]\n"
                        "       %s out.wav mp7 rhythm[+rhythm...] off|qgt bpm bars [events.csv]\n"
                        "       %s out.wav ds64 rhythm-variation off|intro|fill bpm bars [events.csv]\n",
                argv[0], argv[0], argv[0]);
        return 2;
    }

    unsigned bpm_milli, bars;
    Tr66Sequencer seq;
    tr66_seq_init(&seq, RATE, UINT32_C(14293));
    bool fill = false;
    if (!strcmp(argv[2], "ds64")) {
        unsigned id = 0;
        while (id < DS64_PATTERN_COUNT && strcmp(ds64_names[id], argv[3]))
            ++id;
        fill = !strcmp(argv[4], "fill");
        bool intro = !strcmp(argv[4], "intro");
        if (!sp66_seq_drumstar(&seq, id) || (!fill && !intro && strcmp(argv[4], "off"))) {
            fprintf(stderr, "Expected a Drumstar preset such as funk-2 and off, intro or fill.\n");
            return 2;
        }
        if (intro)
            tr66_seq_fill(&seq);
        if (!ds64_observed(id))
            fprintf(stderr, "%s is an inferred Drumstar variation.\n", argv[3]);
    } else if (!strcmp(argv[2], "mp7")) {
        if (!select_mini(&seq, argv[3], argv[4])) {
            fprintf(stderr, "Expected MP7 rhythm names joined by + and off or any of q, g, t.\n");
            return 2;
        }
    } else if (select_roland(&seq, argv)) {
        return 2;
    }
    if (!parse_tempo(argv[5], &bpm_milli) || !parse_number(argv[6], 1, 64, &bars)) {
        fprintf(stderr, "Expected 50–200 BPM and 1–64 bars.\n");
        return 2;
    }
    if (fill && bars < 2) {
        fprintf(stderr, "The fill plays on bar two. Render at least two bars.\n");
        return 2;
    }

    FILE *wave = fopen(argv[1], "wb");
    if (wave == NULL) {
        perror(argv[1]);
        return 1;
    }
    FILE *trace = NULL;
    if (argc == 8) {
        trace = fopen(argv[7], "w");
        if (trace == NULL) {
            perror(argv[7]);
            fclose(wave);
            return 1;
        }
        fputs("frame,voices\n", trace);
        seq.listener = record_hit;
        seq.listener_context = trace;
    }
    tr66_seq_tempo(&seq, bpm_milli);
    tr66_seq_start(&seq);
    if (fill)
        tr66_seq_fill(&seq);
    const uint64_t span = (uint64_t)bars * seq.bar_ticks * RATE * 60000;
    const uint64_t divisor = bpm_milli * TR66_PPQN;
    const uint32_t song_frames = (uint32_t)((span + divisor - 1) / divisor);
    const uint32_t total_frames = song_frames + RATE;
    bool stereo = seq.engine == ENGINE_DS64;
    wave_header(wave, total_frames, stereo ? 2 : 1);

    for (uint32_t frame = 0; frame < total_frames;) {
        const uint32_t boundary = frame < song_frames ? song_frames : total_frames;
        const uint32_t remaining = boundary - frame;
        const unsigned count = remaining < BLOCK ? remaining : BLOCK;
        float mid[BLOCK], side[BLOCK];
        if (frame == song_frames)
            tr66_seq_stop(&seq);
        sp66_seq_render(&seq, mid, stereo ? side : NULL, count);
        for (unsigned i = 0; i < count; ++i) {
            if (stereo) {
                write_sample(wave, mid[i] + side[i]);
                write_sample(wave, mid[i] - side[i]);
            } else {
                write_sample(wave, mid[i]);
            }
        }
        frame += count;
    }
    int status = fclose(wave);
    if (trace != NULL && fclose(trace) != 0)
        status = -1;
    return status == 0 ? 0 : 1;
}
