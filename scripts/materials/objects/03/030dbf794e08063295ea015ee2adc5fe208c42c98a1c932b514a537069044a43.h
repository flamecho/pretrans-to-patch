#ifndef MIYAKO_TITLE_H
#define MIYAKO_TITLE_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    int start_x, start_y, end_x, end_y, source_x, source_y, width, height;
} MiyakoTitlePart;
extern const MiyakoTitlePart miyako_title_parts[5];
typedef struct {
    int active, parameter;
    int x[5], y[5], old_x[5], old_y[5], done[5];
    uint64_t origin_ms, next_ms, last_ms;
    unsigned updates;
    size_t command_position;
} MiyakoTitle;

/* Exact0x40a350 parameter0 only. A nonzero inherited deadline retains the
   native shared1000/30 clock, including a deadline already in the past. */
int miyako_title_begin(MiyakoTitle *title, unsigned parameter, uint64_t now_ms,
                       uint64_t inherited_origin, uint64_t inherited_next);
/*0=no update,2=frame updated,1=last frame updated and wait completed. */
int miyako_title_tick(MiyakoTitle *title, uint64_t now_ms);
#endif
