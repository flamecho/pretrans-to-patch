#ifndef MIYAKO_RESOURCES_H
#define MIYAKO_RESOURCES_H
#include "miyako_formats.h"
#include "miyako_render.h"

enum { MIYAKO_MAX_FILE = 64 * 1024 * 1024, MIYAKO_MAX_IMAGE_PIXELS = 8 * 1024 * 1024 };
int miyako_read_file(const char *path, uint8_t **bytes, size_t *size, size_t limit);
int miyako_load_crx(const char *path, MiyakoSurface *surface, MiyakoCrx *metadata);
int miyako_load_crx_bytes(const uint8_t *file, size_t size, MiyakoSurface *surface, MiyakoCrx *metadata);
void miyako_free_surface(MiyakoSurface *surface);
int miyako_load_font(const char *root, int number, uint8_t **data, size_t *size);
/* Proven default from the archived PC consumer palette (table 0, palette 7). */
int miyako_load_palette(const char *root, unsigned table, unsigned index, uint8_t rgba[16][4]);
int miyako_load_voice(const char *archive, const char *key, MiyakoPcm *metadata, uint8_t **pcm);
#endif
