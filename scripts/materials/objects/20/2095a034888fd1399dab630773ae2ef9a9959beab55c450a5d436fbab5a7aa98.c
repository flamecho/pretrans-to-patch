#include "miyako_bootstrap.h"
#include <string.h>

static uint32_t read_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int miyako_resource_key(char *out, size_t capacity, const uint8_t *key, size_t length) {
    if (!out || !key || !length || length >= capacity) return -1;
    size_t segment = 0;
    for (size_t i = 0; i < length; ++i) {
        unsigned ch = key[i];
        if (ch < 0x20 || ch >= 0x7f || ch == ':' || ch == '*' || ch == '?' || ch == '"' || ch == '<' || ch == '>') return -2;
        if (ch == '/' || ch == '\\') {
            if (!segment || (segment == 1 && out[i - 1] == '.') ||
                (segment == 2 && out[i - 1] == '.' && out[i - 2] == '.')) return -3;
            segment = 0; ch = '/';
        } else ++segment;
        out[i] = (char)(ch >= 'A' && ch <= 'Z' ? ch + 32 : ch);
    }
    if (!segment || (segment == 1 && out[length - 1] == '.') ||
        (segment == 2 && out[length - 1] == '.' && out[length - 2] == '.')) return -3;
    out[length] = 0;
    return 0;
}

static int table(const uint8_t *bytes, size_t size, size_t *position, uint32_t limit,
                 size_t stride, const uint8_t **data, uint32_t *count) {
    if (*position > size || size - *position < 4) return -1;
    uint32_t n = read_u32(bytes + *position);
    *position += 4;
    /* Original reader uses strict '< limit', including the zero-count case. */
    if (n >= limit || n > (size - *position) / stride) return -2;
    *data = bytes + *position;
    *count = n;
    *position += n * stride;
    return 0;
}

int miyako_bootstrap_open(MiyakoBootstrap *out, const uint8_t *bytes, size_t size) {
    if (!out || !bytes || size < 4 + 0x380 || read_u32(bytes) != 7) return -1;
    MiyakoBootstrap parsed;
    memset(&parsed, 0, sizeof(parsed));
    for (unsigned i = 0; i < 7; ++i) {
        const uint8_t *name = bytes + 4 + i * 128;
        const uint8_t *end = memchr(name, 0, 128);
        if (!end) return -2;
        /* Some optional script names can be empty; the startup script cannot. */
        char normalized[128];
        if ((i == 0 || end != name) && miyako_resource_key(normalized, sizeof(normalized), name, (size_t)(end - name))) return -2;
        parsed.scripts[i] = name;
    }
    size_t position = 4 + 0x380;
    if (table(bytes, size, &position, 0xff, 0xc0, &parsed.voice_names, &parsed.voice_count) ||
        table(bytes, size, &position, 0x28a, 0x84, &parsed.chapter_names, &parsed.chapter_count) ||
        table(bytes, size, &position, 0x280, 0x80, &parsed.image_names, &parsed.image_count) ||
        table(bytes, size, &position, 0x400, 0xbc, &parsed.terms, &parsed.term_count)) return -3;
    /* No unparsed/trailing data is silently accepted as a different revision. */
    if (position != size) return -4;
    for (uint32_t i = 0; i < parsed.image_count; ++i) {
        const uint8_t *key = parsed.image_names + i * 128;
        if (!memchr(key, 0, 128)) return -5;
    }
    *out = parsed;
    return 0;
}
