#include "miyako_render.h"
#include "miyako_formats.h"
#include <string.h>

static void blend(uint8_t *dst, const uint8_t *src) {
    unsigned alpha = src[3];
    if (!alpha) return;
    for (int c = 0; c < 3; ++c)
        dst[c] = (uint8_t)((src[c] * alpha + dst[c] * (255 - alpha)) / 255);
    dst[3] = 255;
}

void miyako_rect(MiyakoSurface *dst, int x, int y, int width, int height, uint32_t rgba) {
    if (!dst || !dst->pixels || width < 0 || height < 0) return;
    uint8_t color[4] = {rgba & 255, (rgba >> 8) & 255, (rgba >> 16) & 255, rgba >> 24};
    int right = x + width, bottom = y + height;
    if (right > dst->width) right = dst->width;
    if (bottom > dst->height) bottom = dst->height;
    if (x < 0) x = 0;
    if (y < 0) y = 0;
    for (int row = y; row < bottom; ++row)
        for (int col = x; col < right; ++col)
            blend(dst->pixels + row * dst->stride + col * 4, color);
}

void miyako_clear(MiyakoSurface *dst, uint32_t rgba) {
    if (!dst || !dst->pixels) return;
    for (int y = 0; y < dst->height; ++y) {
        uint8_t *row = dst->pixels + y * dst->stride;
        for (int x = 0; x < dst->width; ++x) {
            row[x * 4] = rgba & 255;
            row[x * 4 + 1] = (rgba >> 8) & 255;
            row[x * 4 + 2] = (rgba >> 16) & 255;
            row[x * 4 + 3] = rgba >> 24;
        }
    }
}

void miyako_blit(MiyakoSurface *dst, const MiyakoSurface *src, int x, int y) {
    if (!dst || !src || !dst->pixels || !src->pixels) return;
    int left = x < 0 ? -x : 0, top = y < 0 ? -y : 0;
    int right = src->width, bottom = src->height;
    if (x + right > dst->width) right = dst->width - x;
    if (y + bottom > dst->height) bottom = dst->height - y;
    for (int row = top; row < bottom; ++row)
        for (int col = left; col < right; ++col)
            blend(dst->pixels + (y + row) * dst->stride + (x + col) * 4,
                   src->pixels + row * src->stride + col * 4);
}

/* Diagnostic ASCII is intentionally separate from the external story font. */
static const char *const ascii_patterns[] = {
    "111101101101111", "010110010010111", "111001111100111", "111001111001111",
    "101101111001001", "111100111001111", "111100111101111", "111001001001001",
    "111101111101111", "111101111001111", /* 0..9 */
    "010101111101101", "110101110101110", "111100100100111", "110101101101110",
    "111100110100111", "111100110100100", "111100101101111", "101101111101101",
    "111010010010111", "001001001101111", "101101110101101", "100100100100111",
    "101111111101101", "101111111111101", "111101101101111", "111101111100100",
    "111101101111001", "110101110101101", "111100111001111", "111010010010010",
    "101101101101111", "101101101101010", "101101111111101", "101101010101101",
    "101101010010010", "111001010100111" /* A..Z */
};

void miyako_ascii(MiyakoSurface *dst, const char *text, int x, int y, uint32_t color) {
    int origin = x;
    for (; *text; ++text) {
        unsigned char ch = (unsigned char)*text;
        if (ch == '\n') { y += 14; x = origin; continue; }
        if (ch >= 'a' && ch <= 'z') ch -= 32;
        const char *pattern = NULL;
        if (ch >= '0' && ch <= '9') pattern = ascii_patterns[ch - '0'];
        else if (ch >= 'A' && ch <= 'Z') pattern = ascii_patterns[ch - 'A' + 10];
        if (pattern) {
            for (int j = 0; j < 5; ++j)
                for (int i = 0; i < 3; ++i)
                    if (pattern[j * 3 + i] == '1') miyako_rect(dst, x + i * 2, y + j * 2, 2, 2, color);
        } else if (ch == '-' || ch == '_') miyako_rect(dst, x, y + (ch == '-' ? 4 : 9), 6, 2, color);
        else if (ch == ':' || ch == '.') {
            miyako_rect(dst, x + 2, y + 8, 2, 2, color);
            if (ch == ':') miyako_rect(dst, x + 2, y + 2, 2, 2, color);
        }
        x += 8;
    }
}

static int glyph(MiyakoSurface *dst, const MiyakoFont *font, size_t index, int x, int y) {
    if (!font || !font->cells || !font->palette || index >= font->bytes / 338) return -1;
    const uint8_t *cell = font->cells + index * 338;
    for (int gy = 0; gy < 26; ++gy) {
        if (y + gy < 0 || y + gy >= dst->height) continue;
        for (int gx = 0; gx < 26; ++gx) {
            if (x + gx < 0 || x + gx >= dst->width) continue;
            int p = gy * 26 + gx;
            uint8_t ink = (cell[p / 2] >> ((p & 1) * 4)) & 15;
            blend(dst->pixels + (y + gy) * dst->stride + (x + gx) * 4, font->palette[ink]);
        }
    }
    return 0;
}

int miyako_text(MiyakoSurface *dst, const MiyakoFont *font, const uint8_t *text,
                size_t length, int x, int y, int max_width, int max_height, int line_height) {
    if (!dst || !dst->pixels || !text || max_width <= 0 || max_height <= 0 || line_height < 1) return -1;
    int origin_x = x, origin_y = y;
    for (size_t p = 0; p < length;) {
        uint8_t lead = text[p++];
        if (!lead) break;
        if (lead == '\r') continue;
        if (lead == '\n') { y += line_height; x = origin_x; continue; }
        if (lead == '$') return -4; /* Unexpanded native macro; never print as ordinary text. */
        if (lead < 0x20 || lead == 0x7f) return -5;
        int full = (lead >= 0x81 && lead <= 0x9f) || (lead >= 0xe0 && lead <= 0xef);
        int advance = full ? 24 : 12;
        if (x - origin_x + advance > max_width || y - origin_y + 26 > max_height) return -2;
        if (full) {
            if (p >= length) return -3;
            size_t index = miyako_font_index(lead, text[p++]);
            if (glyph(dst, font, index, x - 1, y - 1)) return -3;
        } else if (lead < 0x80) {
            char single[2] = {(char)lead, 0};
            miyako_ascii(dst, single, x + 2, y + 8, 0xffffffff);
        } else return -3; /* Halfwidth kana not implemented in the diagnostic path. */
        x += advance;
    }
    return 0;
}

int miyako_vita_viewport(const MiyakoSurface *src, MiyakoSurface *dst) {
    if (!src || !dst || !src->pixels || !dst->pixels || src->width != 1024 || src->height != 576 ||
        dst->width != 960 || dst->height != 544 || src->stride < 4096 || dst->stride < 3840) return -1;
    miyako_clear(dst, 0xff000000);
    for (int y = 0; y < 540; ++y) {
        /* pixel centres, Q8; clamp the outside edge */
        int sy = ((2 * y + 1) * 576 * 128 / 540) - 128;
        if (sy < 0) sy = 0;
        int y0 = sy >> 8, fy = sy & 255;
        int y1 = y0 < 575 ? y0 + 1 : 575;
        for (int x = 0; x < 960; ++x) {
            int sx = ((2 * x + 1) * 1024 * 128 / 960) - 128;
            if (sx < 0) sx = 0;
            int x0 = sx >> 8, fx = sx & 255;
            int x1 = x0 < 1023 ? x0 + 1 : 1023;
            const uint8_t *a = src->pixels + y0 * src->stride + x0 * 4;
            const uint8_t *b = src->pixels + y0 * src->stride + x1 * 4;
            const uint8_t *c = src->pixels + y1 * src->stride + x0 * 4;
            const uint8_t *d = src->pixels + y1 * src->stride + x1 * 4;
            uint8_t *out = dst->pixels + (y + 2) * dst->stride + x * 4;
            for (int k = 0; k < 3; ++k) {
                unsigned top = a[k] * (256 - fx) + b[k] * fx;
                unsigned bottom = c[k] * (256 - fx) + d[k] * fx;
                out[k] = (uint8_t)((top * (256 - fy) + bottom * fy + 32768) >> 16);
            }
            out[3] = 255;
        }
    }
    return 0;
}
