#include "miyako_title.h"
#include <string.h>

/* Exact native PE0x45bbd8 table for0x1c(210,0), ending at its-1 sentinel.
   The two other tables and reversed motion have distinct release logic. */
const MiyakoTitlePart miyako_title_parts[5] = {
    {1024,344,624,344,0,0,400,40},
    {1055,387,624,387,0,40,400,40},
    {1086,430,624,430,0,80,400,40},
    {1117,473,624,473,0,120,400,40},
    {1148,516,624,516,0,160,400,40}
};

static int next_deadline(uint64_t origin, uint64_t now, uint64_t *next) {
    if (now<origin || now-origin>UINT64_MAX/30-1) return -132;
    uint64_t elapsed=now-origin;
    uint64_t frame=((elapsed+1)*30-1)/1000+1;
    uint64_t delay=(frame/30)*1000+((frame%30)*1000)/30;
    if (delay>UINT64_MAX-origin) return -132;
    *next=origin+delay;
    return 0;
}
int miyako_title_begin(MiyakoTitle *title,unsigned parameter,uint64_t now_ms,
                       uint64_t inherited_origin,uint64_t inherited_next) {
    if (!title || title->active || parameter || now_ms>UINT64_MAX-33 ||
        (inherited_next && (inherited_origin>now_ms || inherited_next<inherited_origin))) return -132;
    MiyakoTitle candidate={0};
    candidate.active=1;candidate.last_ms=now_ms;
    candidate.origin_ms=inherited_next ? inherited_origin : now_ms;
    candidate.next_ms=inherited_next ? inherited_next : now_ms+33;
    uint64_t checked;
    if (next_deadline(candidate.origin_ms,now_ms,&checked)) return -132;
    for (unsigned i=0;i<5;++i) {
        candidate.x[i]=candidate.old_x[i]=miyako_title_parts[i].start_x;
        candidate.y[i]=candidate.old_y[i]=miyako_title_parts[i].start_y;
    }
    *title=candidate;
    return 0;
}
static int move(int value,int target) {
    if (value<target) return target-value<32 ? target : value+32;
    return value-target<32 ? target : value-32;
}
int miyako_title_tick(MiyakoTitle *title,uint64_t now_ms) {
    if (!title || !title->active || now_ms<title->last_ms) return -132;
    uint64_t next;
    if (next_deadline(title->origin_ms,now_ms,&next)) return -132;
    title->last_ms=now_ms;
    if (now_ms<title->next_ms) return 0;
    title->next_ms=next;
    unsigned remaining=0;
    for (unsigned i=0;i<5;++i) {
        const MiyakoTitlePart *p=&miyako_title_parts[i];
        title->old_x[i]=title->x[i];title->old_y[i]=title->y[i];
        /* Native completion is checked BEFORE movement: the last arrival
           is drawn once, then the following callback releases the VM. */
        if (title->x[i]==p->end_x && title->y[i]==p->end_y) title->done[i]=1;
        title->x[i]=move(title->x[i],p->end_x);
        title->y[i]=move(title->y[i],p->end_y);
        if (!title->done[i]) ++remaining;
    }
    ++title->updates;
    if (!remaining) { title->active=0;return 1; }
    /*0x40a270 collapses ALL missed clock periods to one update call. */
    return 2;
}
