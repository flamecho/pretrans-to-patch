#ifndef MIYAKO_VITA_MOVIE_VERIFIED_R81_H
#define MIYAKO_VITA_MOVIE_VERIFIED_R81_H
#include "miyako_movie.h"
#include "miyako_chunk_source_r71.h"

typedef struct {
    MiyakoChunkReaderR71 *source;
    uint8_t *chunk_work;
    uint8_t *request_work;
    size_t request_work_size;
} MiyakoVerifiedMovieUserR81;

const MiyakoMovieBackend *miyako_vita_movie_backend_verified_r81(void);
#endif
