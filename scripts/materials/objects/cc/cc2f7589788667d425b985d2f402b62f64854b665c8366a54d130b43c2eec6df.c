#include "miyako_movie.h"
#include "miyako_bootstrap.h"
#include <string.h>

int miyako_movie_init(MiyakoMovie *movie, MiyakoVm *vm,
                     const MiyakoMovieBackend *backend, void *user) {
    if (!movie || !vm || !backend || !backend->start || !backend->poll ||
        !backend->frame || !backend->stop || movie->bound) return -97;
    memset(movie,0,sizeof(*movie));
    movie->vm=vm;movie->backend=*backend;movie->user=user;movie->bound=1;
    return 0;
}
int miyako_movie_begin(MiyakoMovie *movie, const MiyakoInstruction *row) {
    char key[128];
    if (!movie || !movie->bound || movie->active || movie->fault || !row ||
        row->op!=0x39 || !row->text || !row->text_size ||
        miyako_resource_key(key,sizeof(key),row->text,row->text_size)) return -97;
    if (movie->backend.start(movie->user,key)) return -98;
    memcpy(movie->key,key,strlen(key)+1);
    movie->active=1;movie->skip_requested=0;movie->command_position=row->position;
    movie->vm->movie_waiting=1;
    return MIYAKO_VM_MOVIE;
}
int miyako_movie_skip(MiyakoMovie *movie) {
    if (!movie || !movie->bound || !movie->active || movie->fault) return -97;
    movie->skip_requested=1;return 0;
}
int miyako_movie_tick(MiyakoMovie *movie, uint64_t now_ms) {
    if (!movie || !movie->bound || movie->fault) return -97;
    if (movie->clock_ready && now_ms<movie->now_ms) return -99;
    movie->now_ms=now_ms;movie->clock_ready=1;
    if (!movie->active) return 0;
    int playing=movie->skip_requested ? 0 : movie->backend.poll(movie->user,now_ms);
    if (playing<0) { movie->fault=1;return -98; }
    if (playing) return 0;
    if (movie->backend.stop(movie->user)) { movie->fault=1;return -98; }
    movie->active=0;movie->vm->movie_waiting=0;
    if (movie->skip_requested) ++movie->skipped;
    else ++movie->completed;
    movie->skip_requested=0;return 1;
}
int miyako_movie_close(MiyakoMovie *movie) {
    if (!movie || !movie->bound) return 0;
    /* Also retries cleanup retained by a failed backend start. */
    if (movie->backend.stop(movie->user)) return -98;
    movie->vm->movie_waiting=0;
    memset(movie,0,sizeof(*movie));return 0;
}
static uint8_t byte_clamp(int value) {
    return (uint8_t)(value<0 ? 0 : value>255 ? 255 : value);
}
/* Defined floor division for negative chroma terms (no signed-shift assumption). */
static int divided(int value) { return value>=0 ? value/256 : -((-value+255)/256); }
int miyako_movie_nv12(MiyakoSurface *destination, const uint8_t *luma,
                     const uint8_t *chroma, unsigned width, unsigned height,
                     size_t luma_stride, size_t chroma_stride) {
    if (!destination || !destination->pixels || destination->width!=1024 ||
        destination->height!=576 || destination->stride<4096 || !luma || !chroma ||
        !width || !height || width>1920 || height>1088 || (width&1) || (height&1) ||
        luma_stride<width || chroma_stride<width ||
        luma_stride>SIZE_MAX/height || chroma_stride>SIZE_MAX/(height/2) ||
        (size_t)destination->stride>SIZE_MAX/576) return -97;
    for (unsigned y=0;y<576;++y) {
        unsigned sy=y*height/576;
        uint8_t *out=destination->pixels+(size_t)y*destination->stride;
        const uint8_t *yp=luma+(size_t)sy*luma_stride;
        const uint8_t *uv=chroma+(size_t)(sy/2)*chroma_stride;
        for (unsigned x=0;x<1024;++x,out+=4) {
            unsigned sx=x*width/1024;
            int c=(int)yp[sx]-16,d=(int)uv[sx&~1u]-128,e=(int)uv[(sx&~1u)+1]-128;
            out[0]=byte_clamp(divided(298*c+409*e+128));
            out[1]=byte_clamp(divided(298*c-100*d-208*e+128));
            out[2]=byte_clamp(divided(298*c+516*d+128));out[3]=255;
        }
    }
    return 0;
}
