CC ?= cc
CFLAGS ?= -O3 -g -std=c11 -Wall -Wextra -Wpedantic -Werror
BUILD := work/build
HOSTCC ?= $(CC)
BANK_TOOL := tools/ds64_bank.c tools/ds64_bank_tone.c tools/ds64_bank_noise.c
BANK_INPUTS := $(BANK_TOOL) src/ds64_bank.h src/ds64_voices.h src/ds64_tone.h \
               src/ds64_noise.h src/ds64_tone.inc src/ds64_noise.inc
MP7 := src/mp7.c src/mp7_patterns.c src/mp7_tone.c src/mp7_noise.c
DS64 := src/ds64.c src/ds64_patterns.c src/ds64_tone.c src/ds64_noise.c $(BUILD)/ds64_samples.c
CORE := $(MP7) $(DS64) src/tr66.c src/patterns.c src/sequencer.c src/controls.c src/midi.c
HEADERS := $(wildcard src/*.h src/*.inc)

.PHONY: all test
all: $(BUILD)/libtr66.so

$(BUILD):
	mkdir -p $@

$(BUILD)/ds64-bank: $(BANK_INPUTS) | $(BUILD)
	$(HOSTCC) $(CFLAGS) -ffp-contract=off -Isrc $(BANK_TOOL) -o $@ -lm

$(BUILD)/ds64_samples.c: $(BUILD)/ds64-bank
	$< $@.tmp
	mv $@.tmp $@

$(BUILD)/libtr66.so: $(CORE) $(HEADERS) tools/render_stem.c tools/mp7_capture.c tools/ds64_capture.c | $(BUILD)
	$(CC) $(CFLAGS) -fPIC -shared -Isrc $(CORE) tools/render_stem.c tools/mp7_capture.c tools/ds64_capture.c -o $@ -lm

$(BUILD)/test-tr66: $(CORE) $(HEADERS) tests/test_tr66.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tests/test_tr66.c -o $@ -lm

$(BUILD)/test-mp7: $(CORE) $(HEADERS) tests/test_mp7.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tests/test_mp7.c -o $@ -lm

$(BUILD)/test-mp7-patterns: src/mp7_patterns.c $(HEADERS) tests/test_mp7_patterns.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc src/mp7_patterns.c tests/test_mp7_patterns.c -o $@

$(BUILD)/test-ds64: $(CORE) $(HEADERS) tests/test_ds64.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tests/test_ds64.c -o $@ -lm

$(BUILD)/test-ds64-patterns: src/ds64_patterns.c $(HEADERS) tests/test_ds64_patterns.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc src/ds64_patterns.c tests/test_ds64_patterns.c -o $@

test: $(BUILD)/test-ds64 $(BUILD)/test-ds64-patterns $(BUILD)/test-tr66 $(BUILD)/test-mp7 $(BUILD)/test-mp7-patterns
	$(BUILD)/test-ds64
	$(BUILD)/test-ds64-patterns
	$(BUILD)/test-tr66
	$(BUILD)/test-mp7
	$(BUILD)/test-mp7-patterns

$(BUILD)/tr66-render: $(CORE) $(HEADERS) tools/render.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tools/render.c -o $@ -lm

.PHONY: render
render: $(BUILD)/tr66-render

$(BUILD)/ds64-headroom: $(CORE) $(HEADERS) tests/ds64_headroom.c | $(BUILD)
	$(CC) $(CFLAGS) -Isrc $(CORE) tests/ds64_headroom.c -o $@ -lm

.PHONY: ds64-headroom
ds64-headroom: $(BUILD)/ds64-headroom
	$(BUILD)/ds64-headroom
