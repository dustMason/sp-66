cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(tr66_sp1 LANGUAGES C)

# Zephyr's C compiler targets the SP-1. Run the synthesizer on the build
# host, then compile only its read-only tables into the ARM application.
find_program(SP66_HOST_CC NAMES cc clang gcc NO_CMAKE_FIND_ROOT_PATH REQUIRED)
set(ds64_src "${CMAKE_CURRENT_SOURCE_DIR}/../src")
set(ds64_tools "${CMAKE_CURRENT_SOURCE_DIR}/../tools")
set(ds64_generator
    "${ds64_tools}/ds64_bank.c"
    "${ds64_tools}/ds64_bank_tone.c"
    "${ds64_tools}/ds64_bank_noise.c")
set(ds64_tool "${CMAKE_CURRENT_BINARY_DIR}/ds64-bank")
set(ds64_samples "${CMAKE_CURRENT_BINARY_DIR}/ds64_samples.c")
add_custom_command(
    OUTPUT "${ds64_samples}"
    BYPRODUCTS "${ds64_tool}"
    COMMAND "${SP66_HOST_CC}" -O3 -std=c11 -ffp-contract=off
            "-I${ds64_src}" ${ds64_generator} -o "${ds64_tool}" -lm
    COMMAND "${ds64_tool}" "${ds64_samples}.tmp"
    COMMAND "${CMAKE_COMMAND}" -E rename "${ds64_samples}.tmp" "${ds64_samples}"
    DEPENDS ${ds64_generator}
            "${ds64_src}/ds64_bank.h" "${ds64_src}/ds64_voices.h"
            "${ds64_src}/ds64_tone.h" "${ds64_src}/ds64_noise.h"
            "${ds64_src}/ds64_tone.inc" "${ds64_src}/ds64_noise.inc"
    COMMENT "Synthesizing the Drumstar 64 sound bank"
    VERBATIM)

target_include_directories(app PRIVATE ../src)
target_sources(app PRIVATE
    "${ds64_samples}"
    src/main.c
    src/codecs.c
    src/usb_midi.c
    ../src/controls.c
    ../src/ds64.c
    ../src/ds64_patterns.c
    ../src/ds64_tone.c
    ../src/ds64_noise.c
    ../src/midi.c
    ../src/mp7.c
    ../src/mp7_patterns.c
    ../src/mp7_tone.c
    ../src/mp7_noise.c
    ../src/patterns.c
    ../src/sequencer.c
    ../src/tr66.c
)
