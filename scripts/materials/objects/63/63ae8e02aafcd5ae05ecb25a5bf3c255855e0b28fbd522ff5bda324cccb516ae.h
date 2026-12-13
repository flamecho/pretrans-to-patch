#ifndef MIYAKO_TIMELINE_H
#define MIYAKO_TIMELINE_H
#include "miyako_render.h"

enum { MIYAKO_FRAME_WIDTH = 1024, MIYAKO_FRAME_HEIGHT = 576,
       MIYAKO_FRAME_BYTES = 1024 * 576 * 4 };
typedef struct {
    MiyakoSurface shown, from, target;
    uint64_t now_ms, next_ms;
    unsigned interval_ms, increment, phase, blend_weight;
    int active, mode, allow_click, clock_valid;
} MiyakoTimeline;

void miyako_timeline_free(MiyakoTimeline *timeline);
int miyako_timeline_present(MiyakoTimeline *timeline, const MiyakoSurface *frame);
/* Native 20/21/22: crossfade, fade from black, fade to black. */
int miyako_timeline_fade(MiyakoTimeline *timeline, const MiyakoSurface *frame,
                         unsigned mode, unsigned parameter, int effect_speed);
/* Native mode0 (0x428780): repeat 16-level blending, then present the exact
   target after the final40ms hold. This is not a spatial blur kernel. */
int miyako_timeline_accumulate(MiyakoTimeline *timeline, const MiyakoSurface *frame,
                               int effect_speed);
/* Native mode2 (0x425b50): fade the screen captured after dispatcher preparation.
   First step is immediate; subsequent steps/black-frame hold take40ms each. */
int miyako_timeline_fadeout(MiyakoTimeline *timeline, const MiyakoSurface *screen,
                           int effect_speed);
/* Native 0x12 flags0/1 only; amount is in 200ms units. Zero waits for input. */
int miyako_timeline_wait(MiyakoTimeline *timeline, unsigned amount, unsigned flags);
/* Monotonic clock. Returns1 when a wait just completed, otherwise0. */
int miyako_timeline_tick(MiyakoTimeline *timeline, uint64_t now_ms, int confirm);
int miyako_timeline_frame(const MiyakoTimeline *timeline, MiyakoSurface *output);
/* Full opaque framebuffer blend; RGB integer truncation as 0x410cd0/0x410b70. */
int miyako_frame_mix(MiyakoSurface *output, const MiyakoSurface *from,
                     const MiyakoSurface *target, unsigned phase);
#endif
