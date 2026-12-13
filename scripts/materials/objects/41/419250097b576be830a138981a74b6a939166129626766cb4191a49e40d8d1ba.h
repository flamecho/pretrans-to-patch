#ifndef MIYAKO_MENU_H
#define MIYAKO_MENU_H
#include "miyako_ui.h"

/* The supported consumer is native state10/flags0 with ordinary image buttons.
   List menus, sliders, directed geometry navigation and timed input gates are
   separate consumers and must not silently use this implementation. */
typedef struct {
    int active, focus, pressed, clock_valid;
    unsigned remaining, callbacks;
    uint64_t next_ms, last_ms;
    size_t command_position;
} MiyakoMenu;

void miyako_menu_init(MiyakoMenu *menu);
/* Shared native timer5: rearm40ms after a delivered callback, never catch up. */
int miyako_menu_clock(MiyakoMenu *menu, uint64_t now_ms);
int miyako_menu_begin(MiyakoMenu *menu, const MiyakoUi *ui, unsigned amount,
                      unsigned flags, size_t position);
int miyako_menu_tick(MiyakoMenu *menu, int delivered);
int miyako_menu_navigate(MiyakoMenu *menu, const MiyakoUi *ui, int direction);
int miyako_menu_hit(const MiyakoUi *ui, int x, int y);
int miyako_menu_pointer(MiyakoMenu *menu, const MiyakoUi *ui, int x, int y, int held);
#endif
