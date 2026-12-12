cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(tr66_sp1 LANGUAGES C)

target_include_directories(app PRIVATE ../src)
target_sources(app PRIVATE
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
