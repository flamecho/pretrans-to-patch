#include "miyako_breakup.h"
#include <stdlib.h>
#include <string.h>

static unsigned next_random(MiyakoBreakup *effect) {
    effect->random_state=effect->random_state*214013u+2531011u;
    return (effect->random_state>>16)&32767u;
}
void miyako_breakup_init(MiyakoBreakup *effect,uint32_t seed) {
    memset(effect,0,sizeof(*effect));effect->random_state=seed;
}
void miyako_breakup_free(MiyakoBreakup *effect) {
    if (!effect) return;
    free(effect->screen.pixels);free(effect->mask.pixels);
    memset(&effect->screen,0,sizeof(effect->screen));
    memset(&effect->mask,0,sizeof(effect->mask));
    effect->active=effect->finished_frame=0;
}
int miyako_breakup_begin(MiyakoBreakup *effect,unsigned parameter,
                         MiyakoSurface *screen,MiyakoSurface *mask,uint64_t now_ms) {
    if (!effect || effect->active || parameter!=4 || !screen || !mask ||
        !screen->pixels || screen->width!=1024 || screen->height!=576 || screen->stride<4096 ||
        !mask->pixels || mask->width!=800 || mask->height!=32 || mask->stride<3200 ||
        screen->pixels==mask->pixels || now_ms>UINT64_MAX-40) return -134;
    miyako_breakup_free(effect);
    effect->screen=*screen;effect->mask=*mask;
    memset(screen,0,sizeof(*screen));memset(mask,0,sizeof(*mask));
    effect->updates=0;effect->last_ms=effect->next_ms=now_ms;effect->active=1;
    for (unsigned i=0;i<MIYAKO_BREAKUP_TILES;++i) {
        MiyakoBreakupTile *p=&effect->tiles[i];memset(p,0,sizeof(*p));
        int vx=32-(int)(next_random(effect)&31);
        unsigned vertical=next_random(effect);
        if (!(next_random(effect)&1)) vx=(int)(next_random(effect)&31)-32;
        p->life=(int)(next_random(effect)&31)+16;
        p->vx=vx*1024;p->vy=(int)((vertical&31)+32)*1024;p->opacity=16;
        p->x=(int)(i%32)*32768;p->y=(int)(i/32)*32768;
    }
    /*0x41c820/4 overrides every delay and vertical velocity. The first
       random call is discarded; odd parity retains the INITIAL vx. */
    for (unsigned i=0;i<MIYAKO_BREAKUP_TILES;++i) {
        MiyakoBreakupTile *p=&effect->tiles[i];
        (void)next_random(effect);
        if (!(next_random(effect)&1)) p->vx=((int)(next_random(effect)&31)-32)*1024;
        p->vy=(32-(int)(next_random(effect)&48))*1024;
    }
    return 0;
}
static int magenta(const uint8_t *p) { return p[0]==255 && p[1]==0 && p[2]==255; }
static void mask_tile(MiyakoBreakup *effect,unsigned tile) {
    const MiyakoBreakupTile *p=&effect->tiles[tile];
    int sx=p->age*32;
    if (sx<0 || sx>=800) return;
    int left=(int)(tile%32)*32,top=(int)(tile/32)*32;
    for (int y=0;y<32;++y) for (int x=0;x<32 && sx+x<800;++x) {
        const uint8_t *s=effect->mask.pixels+(size_t)y*effect->mask.stride+(sx+x)*4;
        if (magenta(s)) {
            uint8_t *d=effect->screen.pixels+(size_t)(top+y)*effect->screen.stride+(left+x)*4;
            d[0]=255;d[1]=0;d[2]=255;d[3]=255;
        }
    }
}
static void draw_tile(const MiyakoBreakup *effect,unsigned tile,MiyakoSurface *output) {
    const MiyakoBreakupTile *p=&effect->tiles[tile];
    int left=(int)(tile%32)*32,top=(int)(tile/32)*32;
    int dx=p->x/1024,dy=p->y/1024;
    for (int y=0;y<32;++y) {
        int oy=dy+y;if (oy<0 || oy>=576) continue;
        for (int x=0;x<32;++x) {
            int ox=dx+x;if (ox<0 || ox>=1024) continue;
            const uint8_t *s=effect->screen.pixels+(size_t)(top+y)*effect->screen.stride+(left+x)*4;
            if (magenta(s)) continue;
            uint8_t *d=output->pixels+(size_t)oy*output->stride+ox*4;
            for (unsigned c=0;c<3;++c)
                d[c]=(uint8_t)((d[c]*(16-p->opacity)+s[c]*p->opacity)/16);
        }
    }
}
int miyako_breakup_tick(MiyakoBreakup *effect,MiyakoSurface *output,uint64_t now_ms) {
    if (!effect || !output || !output->pixels || output->width!=1024 ||
        output->height!=576 || output->stride<4096 || now_ms<effect->last_ms) return -134;
    effect->last_ms=now_ms;
    if (!effect->active || now_ms<effect->next_ms) return 0;
    if (effect->finished_frame) { effect->active=0;return 1; }
    if (now_ms>UINT64_MAX-40) return -134;
    effect->next_ms=now_ms+40;
    int alive=0;
    for (unsigned i=0;i<MIYAKO_BREAKUP_TILES;++i) {
        MiyakoBreakupTile *p=&effect->tiles[i];
        if (p->life<=0) { p->life=0;continue; }
        if (p->age<0) { ++p->age;continue; }
        /* All multiplies wrap to32bits before signed truncation, matching
           imul/idiv. This project intentionally compiles with -fwrapv. */
        int32_t t=p->time;
        p->x=(int32_t)(i%32)*32768+((p->vx*t)/1024+p->bias)*4;
        p->y=(int32_t)(i/32)*32768-(((t*4008)/1024)*t)/1024-(p->vy*t)/1024;
        if (p->x>=1048576 || p->y>=589824) p->life=0;
        --p->life;p->time+=81;++p->age;
        if (p->life<=16) {
            p->opacity=p->life;
            if (p->life<=0) p->opacity=p->life=0;
        }
    }
    for (unsigned i=0;i<MIYAKO_BREAKUP_TILES;++i) if (effect->tiles[i].life>0) {
        mask_tile(effect,i);alive=1;
    }
    miyako_clear(output,0xff000000);
    for (unsigned i=0;i<MIYAKO_BREAKUP_TILES;++i)
        if (effect->tiles[i].life>0) draw_tile(effect,i,output);
    ++effect->updates;effect->finished_frame=!alive;
    return 0;
}
