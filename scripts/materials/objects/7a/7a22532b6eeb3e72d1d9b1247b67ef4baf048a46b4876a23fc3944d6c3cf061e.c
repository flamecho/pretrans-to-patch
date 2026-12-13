#include "miyako_winset.h"
#include <string.h>

/* Native PE tables0x4b3a18/0x4b3b30/0x4b3d60, this title only.
   Image0/1/2 refers to slots6/7/8; clip rectangles use exclusive ends.
   The separate native hitboxes include both ends. */
const MiyakoWinsetPart miyako_winset_parts[6]={
    {32,24,520,336,0,0,2},{0,256,240,560,0,0,1},
    {400,208,640,560,0,304,1},{560,48,992,114,0,936,2},
    {560,114,992,160,0,1134,2},{560,174,992,208,0,1272,2}
};
const MiyakoWinsetButton miyako_winset_buttons[4]={
    {152,208,472,560,{0,320,320},{656,656,656},1,152,312,400,480},
    {688,358,816,448,{0,128,256},{0,0,0},0,688,358,816,448},
    {840,358,968,448,{0,128,256},{90,90,90},0,840,358,968,448},
    {688,448,968,520,{384,384,384},{0,72,144},0,688,448,968,520}
};
void miyako_winset_begin(MiyakoWinset *menu,uint64_t now_ms) {
    memset(menu,0,sizeof(*menu));menu->active=1;
    menu->pointer_x=menu->pointer_y=-1;
    menu->origin_ms=menu->last_ms=now_ms;
    menu->next_ms=now_ms<=UINT64_MAX-33 ? now_ms+33 : UINT64_MAX;
}
int miyako_winset_input(MiyakoWinset *menu,int x,int y,int held,int clicked) {
    if (!menu || !menu->active || (held!=0 && held!=1) || (clicked!=0 && clicked!=1)) return -95;
    menu->pointer_x=x;menu->pointer_y=y;menu->held=held;
    menu->click_pending|=clicked;return 0;
}
int miyako_winset_hit(int x,int y) {
    /* At shared boundaries native checks every button. Return first only for
       controller focus; the tick loop below retains all native matches. */
    for (int i=0;i<4;++i) {
        const MiyakoWinsetButton *b=&miyako_winset_buttons[i];
        if (x>=b->hit_left && x<=b->hit_right && y>=b->hit_top && y<=b->hit_bottom) return i;
    }
    return -1;
}
int miyako_winset_tick(MiyakoWinset *menu,MiyakoVm *vm,MiyakoSfx *sfx,uint64_t now_ms) {
    if (!menu || !vm || !menu->active || now_ms<menu->last_ms ||
        now_ms-menu->origin_ms>UINT64_MAX/30-1) return -95;
    menu->last_ms=now_ms;
    if (now_ms<menu->next_ms) return 0;
    uint64_t elapsed=now_ms-menu->origin_ms;
    uint64_t next_frame=((elapsed+1)*30-1)/1000+1;
    /* Avoid multiplying an enormous time by1000 or adding past the clock. */
    uint64_t delay=(next_frame/30)*1000+((next_frame%30)*1000)/30;
    if (delay>UINT64_MAX-menu->origin_ms) return -95;
    menu->next_ms=menu->origin_ms+delay;
    int click=menu->click_pending;menu->click_pending=0;
    memset(menu->restore,0,sizeof(menu->restore));
    memset(menu->draw,0,sizeof(menu->draw));
    /* 0x430a00 restores changed regions before drawing.0x430bb0 redraws the
       selected pressed image every frame, without changing its state field.
       Its alpha therefore accumulates on the persistent shown framebuffer. */
    menu->selected_draw=menu->selected+1;
    for (int i=0;i<4;++i) {
        if (i==menu->selected+1) continue;
        const MiyakoWinsetButton *b=&miyako_winset_buttons[i];
        int hit=menu->pointer_x>=b->hit_left && menu->pointer_x<=b->hit_right &&
                menu->pointer_y>=b->hit_top && menu->pointer_y<=b->hit_bottom;
        int state=!hit ? 1 : menu->held ? 3 : 2;
        menu->restore[i]=menu->state[i]!=state;
    }
    for (int i=0;i<4;++i) {
        if (i==menu->selected+1) continue;
        const MiyakoWinsetButton *b=&miyako_winset_buttons[i];
        int hit=menu->pointer_x>=b->hit_left && menu->pointer_x<=b->hit_right &&
                menu->pointer_y>=b->hit_top && menu->pointer_y<=b->hit_bottom;
        int state=!hit ? 1 : menu->held ? 3 : 2;
        if (menu->state[i]!=state) menu->draw[i]=state;
        if (state==2 && menu->state[i]==1) {
            int sound=miyako_sfx_play(sfx,i==0 ? 407u : 2u);
            if (sound) return sound;
        }
        menu->state[i]=state;
        if (hit && click) {
            if (!i) return -96; /*0x42fff0/0x42e3f0: animation+voice not ported*/
            int sound=miyako_sfx_play(sfx,1);
            if (sound) return sound;
            if (i==1 || i==2) menu->selected=i-1;
            else {
                if (miyako_vm_set(vm,3,50,menu->selected)) return -95;
                menu->active=0;vm->interaction_waiting=0;return 1;
            }
        }
    }
    return 2;
}
