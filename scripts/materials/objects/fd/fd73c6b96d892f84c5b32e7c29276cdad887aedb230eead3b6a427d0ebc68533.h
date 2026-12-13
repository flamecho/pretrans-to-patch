#ifndef MIYAKO_RESAMPLE_H
#define MIYAKO_RESAMPLE_H
#include <stdint.h>
#include <stddef.h>
/* Finite one-shot PCM to Vita MAIN's48000Hz. Integer linear interpolation;
   final fractional frame holds the last input sample, no intermediate silence. */
int miyako_resample_48000(const int16_t *input, size_t frames, unsigned channels,
                          unsigned rate, int16_t *output, size_t capacity,
                          size_t *written);
#endif
