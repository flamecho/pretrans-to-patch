#include "miyako_timeline.h"
#include <stdlib.h>
#include <string.h>

static int valid(const MiyakoSurface *s) {
    return s && s->pixels && s->width > 0 && s->width <= 8192 &&
        s->height > 0 && s->height <= 8192 && s->stride >= s->width * 4 &&
        (size_t)s->stride <= SIZE_MAX / (size_t)s->height;
}
static int standard(const MiyakoSurface *s) {
    return valid(s) && s->width == MIYAKO_FRAME_WIDTH && s->height == MIYAKO_FRAME_HEIGHT;
}
int miyako_frame_mix(MiyakoSurface *out, const MiyakoSurface *from,
                     const MiyakoSurface *target, unsigned phase) {
    if (!valid(out) || !valid(from) || !valid(target) || phase > 256 ||
        out->width != from->width || out->height != from->height ||
        out->width != target->width || out->height != target->height) return -80;
    for (int y = 0; y < out->height; ++y) {
        uint8_t *d = out->pixels + (size_t)y * out->stride;
        const uint8_t *a = from->pixels + (size_t)y * from->stride;
        const uint8_t *b = target->pixels + (size_t)y * target->stride;
        for (int x = 0; x < out->width; ++x, d += 4, a += 4, b += 4) {
            for (unsigned c = 0; c < 3; ++c) d[c] = (uint8_t)((a[c] * (256 - phase) + b[c] * phase) >> 8);
            d[3] = 255;
        }
    }
    return 0;
}
static void black(MiyakoSurface *s) {
    memset(s->pixels, 0, MIYAKO_FRAME_BYTES);
    for (size_t i = 3; i < MIYAKO_FRAME_BYTES; i += 4) s->pixels[i] = 255;
}
static int allocate(MiyakoTimeline *t) {
    if (t->shown.pixels) return 0;
    uint8_t *memory = malloc(3 * MIYAKO_FRAME_BYTES);
    if (!memory) return -81;
    t->shown = (MiyakoSurface){memory,1024,576,4096};
    t->from = (MiyakoSurface){memory + MIYAKO_FRAME_BYTES,1024,576,4096};
    t->target = (MiyakoSurface){memory + 2 * MIYAKO_FRAME_BYTES,1024,576,4096};
    black(&t->shown); black(&t->from); black(&t->target);
    return 0;
}
static void copy(MiyakoSurface *out, const MiyakoSurface *frame) {
    for (int y = 0; y < MIYAKO_FRAME_HEIGHT; ++y)
        memcpy(out->pixels + (size_t)y * out->stride,
               frame->pixels + (size_t)y * frame->stride, MIYAKO_FRAME_WIDTH * 4);
}
void miyako_timeline_free(MiyakoTimeline *t) {
    if (!t) return;
    free(t->shown.pixels); memset(t, 0, sizeof(*t));
}
int miyako_timeline_present(MiyakoTimeline *t, const MiyakoSurface *frame) {
    if (!t || t->active || !standard(frame)) return -80;
    if (allocate(t)) return -81;
    copy(&t->shown, frame); return 0;
}
int miyako_timeline_fade(MiyakoTimeline *t, const MiyakoSurface *frame,
                         unsigned mode, unsigned parameter, int effect_speed) {
    if (!t || t->active || !standard(frame) || mode < 20 || mode > 22 || parameter > 255 ||
        effect_speed < 0 || effect_speed > 3) return -80;
    /* 0x469028 defaults / 0x469038 explicit speed table. */
    static const unsigned defaults[] = {8,16,32,64};
    static const unsigned explicit_speeds[] = {64,64,32,16,8,4,2,1};
    unsigned interval = parameter > 7 ? (parameter * 5 - 35) * 8 : 40;
    unsigned increment = (parameter > 7 ? 1 : parameter ? explicit_speeds[parameter] : defaults[effect_speed]) * 2;
    if (UINT64_MAX - t->now_ms < interval) return -82;
    if (allocate(t)) return -81;
    copy(&t->target, frame);
    if (mode == 20) copy(&t->from, &t->shown);
    else if (mode == 21) black(&t->from);
    else { copy(&t->from, frame); black(&t->target); }
    copy(&t->shown, &t->from);
    t->interval_ms = interval; t->increment = increment; t->phase = 0;
    t->next_ms = t->now_ms + interval; t->mode = (int)mode;
    t->active = 1; t->allow_click = 0;
    return 0;
}
int miyako_timeline_accumulate(MiyakoTimeline *t, const MiyakoSurface *frame, int effect_speed) {
    if (!t || t->active || !standard(frame) || effect_speed < 0 || effect_speed > 3) return -80;
    if (UINT64_MAX - t->now_ms < 40) return -82;
    if (allocate(t)) return -81;
    static const unsigned weights[] = {3,6,8,10};
    copy(&t->target,frame); copy(&t->from,&t->shown);
    t->blend_weight=weights[effect_speed]; t->increment=1u << effect_speed;
    /* The PC loop blends its first frame before waiting, not40ms later. */
    int result=miyako_frame_mix(&t->shown,&t->shown,&t->target,t->blend_weight*16);
    if (result) return result;
    t->phase=t->increment; t->interval_ms=40; t->next_ms=t->now_ms+40;
    t->mode=0; t->active=1; t->allow_click=0;
    return 0;
}
int miyako_timeline_fadeout(MiyakoTimeline *t, const MiyakoSurface *screen, int effect_speed) {
    if (!t || t->active || !standard(screen) || effect_speed < 0 || effect_speed > 3) return -80;
    if (UINT64_MAX - t->now_ms < 40) return -82;
    if (allocate(t)) return -81;
    copy(&t->from,screen); black(&t->target);
    t->increment=1u << effect_speed; t->phase=t->increment; t->interval_ms=40;
    int result=miyako_frame_mix(&t->shown,&t->from,&t->target,t->phase*16);
    if (result) return result;
    t->next_ms=t->now_ms+40; t->mode=2; t->active=1; t->allow_click=0;
    return 0;
}
int miyako_timeline_wait(MiyakoTimeline *t, unsigned amount, unsigned flags) {
    if (!t || t->active || flags > 1 || amount > 255 ||
        UINT64_MAX - t->now_ms < amount * 200u) return -80;
    t->mode = 0x12; t->active = 1; t->allow_click = flags == 1 || !amount;
    t->interval_ms = amount * 200u;
    t->next_ms = amount ? t->now_ms + amount * 200u : UINT64_MAX;
    return 0;
}
int miyako_timeline_tick(MiyakoTimeline *t, uint64_t now_ms, int confirm) {
    if (!t || (confirm != 0 && confirm != 1) || (t->clock_valid && now_ms < t->now_ms)) return -82;
    t->now_ms = now_ms; t->clock_valid = 1;
    if (!t->active) return 0;
    if (t->mode == 0x12) {
        if ((confirm && t->allow_click) || (t->interval_ms && now_ms >= t->next_ms)) {
            t->active = 0; return 1;
        }
        return 0;
    }
    if (now_ms < t->next_ms) return 0;
    if (t->mode == 0) {
        uint64_t frames=1+(now_ms-t->next_ms)/40;
        unsigned remaining=(16-t->phase)/t->increment;
        if (frames>remaining) {
            /* The native loop holds the last mixed frame, then copies exactly. */
            copy(&t->shown,&t->target); t->phase=16; t->active=0;
            return 1;
        }
        if (UINT64_MAX-t->next_ms < frames*40) return -82;
        /* At most15 recurrence steps, even after a very large clock jump. */
        for (unsigned i=0; i<(unsigned)frames; ++i) {
            int result=miyako_frame_mix(&t->shown,&t->shown,&t->target,t->blend_weight*16);
            if (result) return result;
            t->phase+=t->increment;
        }
        t->next_ms+=frames*40;
        return 0;
    }
    if (t->mode == 2) {
        uint64_t frames=1+(now_ms-t->next_ms)/40;
        unsigned remaining=(16-t->phase)/t->increment;
        if (frames>remaining) { t->phase=16; t->active=0; }
        else {
            if (UINT64_MAX-t->next_ms < frames*40) return -82;
            t->phase+=(unsigned)frames*t->increment;
            t->next_ms+=frames*40;
        }
        /* 0x410920 applies floor(sourceRGB * (16-phase) /16).
           The final phase is the native opaque black fill (palette index0). */
        int result=miyako_frame_mix(&t->shown,&t->from,&t->target,t->phase*16);
        if (result) return result;
        return !t->active;
    }
    /* At most128 blend steps. Large elapsed times cannot create unbounded loops. */
    uint64_t frames = 1 + (now_ms - t->next_ms) / t->interval_ms;
    unsigned remaining = (256 - t->phase + t->increment - 1) / t->increment;
    /* Native cleanup happens on the tick following the full-intensity frame. */
    if (frames > remaining) { t->phase = 256; t->active = 0; }
    else {
        if (UINT64_MAX - t->next_ms < frames * t->interval_ms) return -82;
        t->phase += (unsigned)frames * t->increment;
        if (t->phase > 256) t->phase=256;
        t->next_ms += frames * t->interval_ms;
    }
    int result = miyako_frame_mix(&t->shown, &t->from, &t->target, t->phase);
    if (result) return result;
    return !t->active;
}
int miyako_timeline_frame(const MiyakoTimeline *t, MiyakoSurface *out) {
    if (!t || !standard(out) || !t->shown.pixels) return -80;
    copy(out, &t->shown); return 0;
}
