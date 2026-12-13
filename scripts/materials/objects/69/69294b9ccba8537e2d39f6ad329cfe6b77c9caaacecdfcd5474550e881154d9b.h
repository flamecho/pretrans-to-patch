#ifndef MIYAKO_DISPLAY_H
#define MIYAKO_DISPLAY_H
#include "miyako_vm.h"

enum { MIYAKO_DISPLAY_LIMIT = 60, MIYAKO_TEMPLATE_COUNT = 7 };
/* Native eight-word display entry, plus bounded MES text-record reference. */
typedef struct {
    int32_t x, y, flags, condition, source_x, source_y, width, height;
    size_t text_position;
    /* Immutable source retained by the session, independent of current MES. */
    MiyakoMes text_mes;
} MiyakoDisplayItem;

typedef struct {
    MiyakoVm *vm;
    MiyakoDisplayItem lists[2][MIYAKO_DISPLAY_LIMIT];
    unsigned counts[2], active_list;
    MiyakoDisplayItem templates[MIYAKO_TEMPLATE_COUNT][30];
    unsigned template_counts[MIYAKO_TEMPLATE_COUNT];
    int32_t origin_x, origin_y, next_condition;
    int pending_composition;
} MiyakoDisplay;

void miyako_display_init(MiyakoDisplay *display, MiyakoVm *vm);
/* Event callback for proven display instructions; unknown commands return -20. */
int miyako_display_event(void *user, const MiyakoInstruction *row);
/* Returns 1=visible, 0=hidden, negative=unimplemented variable source. */
int miyako_display_visible(MiyakoVm *vm, int32_t condition);
#endif
