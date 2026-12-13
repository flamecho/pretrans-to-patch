#ifndef MIYAKO_MOVIE_FILE_BRIDGE_R80_H
#define MIYAKO_MOVIE_FILE_BRIDGE_R80_H
#include "miyako_chunk_source_r71.h"

enum {
    MIYAKO_MOVIE_FILE_INVALID_R80 = -450,
    MIYAKO_MOVIE_FILE_BUSY_R80 = -451,
    MIYAKO_MOVIE_FILE_READ_R80 = -452,
    MIYAKO_MOVIE_FILE_PATH_R80 = -453,
    MIYAKO_MOVIE_FILE_STALE_R80 = -454,
    MIYAKO_MOVIE_FILE_MAX_READ_R80 = 65536
};

typedef int32_t MiyakoMovieFileHandleR80;
typedef int (*MiyakoMovieOpenFileR80)(void *object, const char *filename);
typedef int (*MiyakoMovieCloseFileR80)(void *object);
typedef int (*MiyakoMovieReadOffsetR80)(void *object, uint8_t *buffer, uint64_t position, uint32_t length);
typedef uint64_t (*MiyakoMovieSizeFileR80)(void *object);
typedef struct {
    void *objectPointer;
    MiyakoMovieOpenFileR80 open;
    MiyakoMovieCloseFileR80 close;
    MiyakoMovieReadOffsetR80 readOffset;
    MiyakoMovieSizeFileR80 size;
} MiyakoMovieFileReplacementR80;
typedef struct MiyakoMovieFileBridgeR80 MiyakoMovieFileBridgeR80;

struct MiyakoMovieFileBridgeR80 {
    MiyakoMovieFileBridgeR80 *self;
    MiyakoChunkReaderR71 *source;
    uint8_t *chunk_work;
    uint8_t *request_work;
    size_t request_work_size;
    uint64_t size;
    int32_t handle;
    unsigned open, busy;
    int fault;
};

/* The source reader/catalog/work and request work are borrowed immutable
 * storage. No fd, OS path, heap, thread, decoder or player ownership.
 * The bridge maps only the prepared MP4 member and accepts bounded canonical
 * aliases; it never opens the original WMV. readOffset stages one complete
 * <=64KiB request before publishing to the AvPlayer buffer, so a cross-chunk
 * failure cannot expose a verified prefix. Larger decoder requests fail closed
 * and must be split by the player/adapter. A single active handle is allowed.
 * The caller must serialize callbacks and close only after no read is active.
 */
int miyako_movie_file_bridge_init_r80(MiyakoMovieFileBridgeR80 *bridge,
    MiyakoChunkReaderR71 *source, uint8_t *chunk_work, uint8_t *request_work,
    size_t request_work_size);
int miyako_movie_file_bridge_replacement_r80(MiyakoMovieFileBridgeR80 *bridge,
    MiyakoMovieFileReplacementR80 *replacement);
int miyako_movie_file_bridge_observe_r80(const MiyakoMovieFileBridgeR80 *bridge,
    unsigned *open, int *fault);
#endif
