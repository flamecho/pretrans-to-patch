#include "miyako_menu.h"
#include <limits.h>
#include <string.h>

void miyako_menu_init(MiyakoMenu *menu) {
    memset(menu,0,sizeof(*menu));menu->focus=-1;
}
int miyako_menu_clock(MiyakoMenu *menu,uint64_t now_ms) {
    if (!menu || (menu->clock_valid && now_ms<menu->last_ms) || now_ms>UINT64_MAX-40) return -134;
    int due=menu->clock_valid && now_ms>=menu->next_ms;
    if (!menu->clock_valid || due) menu->next_ms=now_ms+40;
    menu->last_ms=now_ms;menu->clock_valid=1;
    return due;
}
int miyako_menu_begin(MiyakoMenu *menu,const MiyakoUi *ui,unsigned amount,
                      unsigned flags,size_t position) {
    if (!menu || !ui || !ui->vm || menu->active || !menu->clock_valid ||
        flags || amount>255 || ui->navigation || !ui->count || ui->count>MIYAKO_BUTTON_LIMIT) return -133;
    for (unsigned i=0;i<ui->count;++i) {
        const MiyakoButton *b=&ui->buttons[i];
        if (b->kind || b->condition!=-1 || b->part_count!=3 || !b->label[0] ||
            !memchr(b->label,0,sizeof(b->label)) ||
            b->label[0]=='*' || b->label[0]==';' || b->left>=b->right || b->top>=b->bottom) return -133;
        static const int modes[3]={9,1,2};
        for (unsigned j=0;j<3;++j) {
            const MiyakoButtonPart *p=&b->parts[j];
            if (p->mode!=modes[j] || p->width<=0 || p->height<=0 ||
                p->style<0 || p->style>=MIYAKO_BUTTON_PARTS-1 || p->style==9) return -133;
        }
    }
    if (menu->focus<0 || (unsigned)menu->focus>=ui->count) menu->focus=-1;
    menu->active=1;menu->pressed=0;menu->remaining=amount*200u/40u;
    menu->callbacks=0;menu->command_position=position;
    return 0;
}
int miyako_menu_tick(MiyakoMenu *menu,int delivered) {
    if (!menu || (delivered!=0 && delivered!=1)) return -134;
    if (!menu->active || !delivered) return 0;
    ++menu->callbacks;
    if (menu->remaining && !--menu->remaining) { menu->active=0;return 1; }
    return 0;
}
int miyako_menu_navigate(MiyakoMenu *menu,const MiyakoUi *ui,int direction) {
    if (!menu || !ui || !menu->active || !ui->count || ui->navigation ||
        (direction!=1 && direction!=-1)) return -133;
    int old=menu->focus,next;
    if (old<0 || (unsigned)old>=ui->count) next=direction>0 ? 0 : (int)ui->count-1;
    else next=(old+(int)ui->count+direction)%(int)ui->count;
    menu->focus=next;if (next!=old) menu->pressed=0;
    return next!=old;
}
int miyako_menu_hit(const MiyakoUi *ui,int x,int y) {
    if (!ui || ui->count>MIYAKO_BUTTON_LIMIT) return -1;
    for (unsigned i=0;i<ui->count;++i) {
        const MiyakoButton *b=&ui->buttons[i];
        /* Native pointer hit uses strict interior edges. */
        if (!b->kind && b->left<x && x<b->right && b->top<y && y<b->bottom) return (int)i;
    }
    return -1;
}
int miyako_menu_pointer(MiyakoMenu *menu,const MiyakoUi *ui,int x,int y,int held) {
    if (!menu || !ui || !menu->active || (held!=0 && held!=1)) return -133;
    int next=miyako_menu_hit(ui,x,y);
    int changed=next!=menu->focus || (next>=0 && held!=menu->pressed);
    menu->focus=next;menu->pressed=next>=0 && held;
    return changed;
}
