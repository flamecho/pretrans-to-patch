#ifndef MIYAKO_BOOTSTRAP_H
#define MIYAKO_BOOTSTRAP_H
#include <stddef.h>
#include <stdint.h>

/* This title's version-7 names.dat. Views borrow the caller's immutable bytes. */
typedef struct {
    const uint8_t *scripts[7];
    const uint8_t *voice_names, *chapter_names, *image_names, *terms;
    uint32_t voice_count, chapter_count, image_count, term_count;
} MiyakoBootstrap;

int miyako_bootstrap_open(MiyakoBootstrap *out, const uint8_t *bytes, size_t size);
/* ASCII relative resource keys only; rejects traversal, absolute paths and NULs. */
int miyako_resource_key(char *out, size_t capacity, const uint8_t *key, size_t length);
#endif
