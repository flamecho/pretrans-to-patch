#ifndef MIYAKO_SAKURA_H
#define MIYAKO_SAKURA_H
#include "miyako_render.h"

enum { MIYAKO_SAKURA_LIMIT = 50 };
typedef struct {
    int type, x, y, anchor_x, initial_y, layer;
    int amplitude, angle_step, fall, frame_delay, frame_ticks, frame, angle;
} MiyakoPetal;
typedef struct {
    MiyakoPetal petals[MIYAKO_SAKURA_LIMIT];
    MiyakoSurface image;
    uint32_t random_state;
    uint64_t next_ms;
    unsigned count, callbacks, updates;
    int mode, parameter, enabled, alternate, from_slot8, color_key;
} MiyakoSakura;

void miyako_sakura_init(MiyakoSakura *effect, uint32_t seed);
/* Stop frees only the separately owned image, preserving the random stream
   and alternate-callback state, as the native teardown does. */
void miyako_sakura_stop(MiyakoSakura *effect);
/* Takes ownership of image only on success. This revision supports the
   independently traced title mode1/parameter2; others remain explicit errors. */
int miyako_sakura_begin(MiyakoSakura *effect, int mode, int parameter, int enabled,
                        MiyakoSurface *image, int color_key, uint64_t now_ms);
int miyako_sakura_tick(MiyakoSakura *effect, uint64_t now_ms, int suspended);
int miyako_sakura_draw(const MiyakoSakura *effect, MiyakoSurface *output);
#endif
