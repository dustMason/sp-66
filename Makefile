CC ?= cc
CFLAGS ?= -O3 -g -std=c11 -Wall -Wextra -Wpedantic -Werror
BUILD := work/build
MP7 := src/mp7.c src/mp7_patterns.c src/mp7_tone.c src/mp7_noise.c
CORE := $(MP7) src/tr66.c src/patterns.c src/sequencer.c src/controls.c src/midi.c
HEADERS := $(wildcard src/mp7*.h src/mp7*.inc) src/tr66.h src/patterns.h src/sequencer.h src/controls.h src/midi.h src/voice_patches.inc

.PHONY: all test
all: $(BUILD)/libtr66.so

$(BUILD):
	mkdir -p $@

$(BUILD)/libtr66.so: $(CORE) $(HEADERS) tools/render_stem.c tools/mp7_capture.c | $(BUILD)
	$(CC) $(CFLAGS) -fPIC -shared -Isrc $(CORE) tools/render_stem.c tools/mp7_capture.c -o $@ -lm

$(BUILD)/test-tr66: $(CORE) $(HEADERS) tests/test_tr66.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tests/test_tr66.c -o $@ -lm

$(BUILD)/test-mp7: $(CORE) $(HEADERS) tests/test_mp7.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tests/test_mp7.c -o $@ -lm

$(BUILD)/test-mp7-patterns: src/mp7_patterns.c $(HEADERS) tests/test_mp7_patterns.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc src/mp7_patterns.c tests/test_mp7_patterns.c -o $@

test: $(BUILD)/test-tr66 $(BUILD)/test-mp7 $(BUILD)/test-mp7-patterns
	$(BUILD)/test-tr66
	$(BUILD)/test-mp7
	$(BUILD)/test-mp7-patterns

$(BUILD)/tr66-render: $(CORE) $(HEADERS) tools/render.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tools/render.c -o $@ -lm

.PHONY: render
render: $(BUILD)/tr66-render
