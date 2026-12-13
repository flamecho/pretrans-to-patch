#ifndef MIYAKO_BREAKUP_H
#define MIYAKO_BREAKUP_H
#include "miyako_timeline.h"

enum { MIYAKO_BREAKUP_TILES = 32 * 18 };
typedef struct {
    int32_t life, age, opacity, x, y, vx, vy, bias, time;
} MiyakoBreakupTile;
typedef struct {
    MiyakoSurface screen, mask;
    MiyakoBreakupTile tiles[MIYAKO_BREAKUP_TILES];
    uint32_t random_state;
    uint64_t last_ms, next_ms;
    size_t command_position;
    unsigned updates;
    int active, finished_frame;
} MiyakoBreakup;

void miyako_breakup_init(MiyakoBreakup *effect, uint32_t seed);
void miyako_breakup_free(MiyakoBreakup *effect);
/* Transfers both allocations on success. Only native mode14/parameter4.
   Private deterministic RNG arithmetic; PC wall-clock call order is unknown. */
int miyako_breakup_begin(MiyakoBreakup *effect, unsigned parameter,
                         MiyakoSurface *screen, MiyakoSurface *mask, uint64_t now_ms);
/* First update is immediate. Late deliveries execute one update, then hold40ms.
   Returns1 only after the final black frame has also been held40ms. */
int miyako_breakup_tick(MiyakoBreakup *effect, MiyakoSurface *output, uint64_t now_ms);
#endif
