/* ARM32 kernel 3.18 input ABI, independent of musl's 64-bit timeval. */
#ifndef COMPAS_M6_INPUT_COMPAT_H
#define COMPAS_M6_INPUT_COMPAT_H
#if defined(__arm__) && !defined(__aarch64__)
#define input_event m6_unused_libc_timeval_input_event
#include_next <linux/input.h>
#undef input_event
#include <stdint.h>
#include <stddef.h>
struct input_event {
    struct { int32_t tv_sec, tv_usec; } time;
    uint16_t type, code;
    int32_t value;
};
_Static_assert(sizeof(struct input_event)==16,"M6 evdev wire size");
_Static_assert(offsetof(struct input_event,type)==8,"M6 evdev type offset");
#else
#include_next <linux/input.h>
#endif
#endif
