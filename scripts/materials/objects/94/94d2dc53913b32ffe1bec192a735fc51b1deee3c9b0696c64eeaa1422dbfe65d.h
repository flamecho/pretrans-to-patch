#ifndef MIYAKO_MOVIE_H
#define MIYAKO_MOVIE_H
#include "miyako_render.h"
#include "miyako_vm.h"

/* poll returns1 while opening/playing,0 only after a real completion, or a
   negative error. stop must join audio before releasing player frame memory. */
typedef struct {
    int (*start)(void *user, const char *resource_key);
    int (*poll)(void *user, uint64_t now_ms);
    int (*frame)(void *user, MiyakoSurface *destination);
    int (*stop)(void *user);
} MiyakoMovieBackend;
typedef struct {
    MiyakoMovieBackend backend;
    void *user;
    MiyakoVm *vm;
    int bound, active, skip_requested, fault;
    size_t command_position;
    uint64_t now_ms;
    int clock_ready;
    unsigned completed, skipped;
    char key[128];
} MiyakoMovie;

int miyako_movie_init(MiyakoMovie *movie, MiyakoVm *vm,
                     const MiyakoMovieBackend *backend, void *user);
int miyako_movie_begin(MiyakoMovie *movie, const MiyakoInstruction *row);
int miyako_movie_tick(MiyakoMovie *movie, uint64_t now_ms);
int miyako_movie_skip(MiyakoMovie *movie);
int miyako_movie_close(MiyakoMovie *movie);
/* Adapter contract: limited-range BT.601 NV12, even dimensions, explicit
   padded plane strides. The output covers the logical1024x576 viewport. */
int miyako_movie_nv12(MiyakoSurface *destination, const uint8_t *luma,
                     const uint8_t *chroma, unsigned width, unsigned height,
                     size_t luma_stride, size_t chroma_stride);
#endif
