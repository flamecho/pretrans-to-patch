#ifndef MIYAKO_RENDER_H
#define MIYAKO_RENDER_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t *pixels; /* straight RGBA, top down */
    int width, height, stride;
} MiyakoSurface;

typedef struct {
    const uint8_t *cells;
    size_t bytes;
    const uint8_t (*palette)[4]; /* sixteen RGBA entries */
} MiyakoFont;

void miyako_clear(MiyakoSurface *dst, uint32_t rgba);
void miyako_rect(MiyakoSurface *dst, int x, int y, int width, int height, uint32_t rgba);
void miyako_blit(MiyakoSurface *dst, const MiyakoSurface *src, int x, int y);
/* No hidden reflow: exact LF, 24px full-width advance, 12px ASCII advance. */
int miyako_text(MiyakoSurface *dst, const MiyakoFont *font, const uint8_t *text,
                size_t length, int x, int y, int max_width, int max_height, int line_height);
void miyako_ascii(MiyakoSurface *dst, const char *text, int x, int y, uint32_t color);
/* Bilinear, aspect-preserving 1024x576 -> 960x540, vertically centred in 544. */
int miyako_vita_viewport(const MiyakoSurface *src, MiyakoSurface *dst);
#endif
