#ifndef MIYAKO_WINSET_H
#define MIYAKO_WINSET_H
#include "miyako_sfx.h"
typedef struct { int x,y,right,bottom, source_x,source_y, image; } MiyakoWinsetPart;
typedef struct {
    int x,y,right,bottom, source_x[3],source_y[3],image;
    int hit_left,hit_top,hit_right,hit_bottom;
} MiyakoWinsetButton;
extern const MiyakoWinsetPart miyako_winset_parts[6];
extern const MiyakoWinsetButton miyako_winset_buttons[4];
typedef struct {
    int active, selected, state[4], pointer_x,pointer_y,held,click_pending;
    int restore[4],draw[4],selected_draw;
    uint64_t origin_ms, last_ms, next_ms;
    size_t command_position;
} MiyakoWinset;
/* Source evidence: init0x42fd70, input0x430bb0, actions0x430060.
   Fortune animation (button0) deliberately stops with-96 until ported. */
void miyako_winset_begin(MiyakoWinset *menu,uint64_t now_ms);
int miyako_winset_input(MiyakoWinset *menu,int x,int y,int held,int clicked);
int miyako_winset_hit(int x,int y);
/*0=not due,2=redraw,1=finished,<0=explicit error. 30Hz native schedule. */
int miyako_winset_tick(MiyakoWinset *menu,MiyakoVm *vm,MiyakoSfx *sfx,uint64_t now_ms);
#endif
