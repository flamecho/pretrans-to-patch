#ifndef MIYAKO_MOVIE_FILE_GUARD_R82_H
#define MIYAKO_MOVIE_FILE_GUARD_R82_H
#include "miyako_chunk_source_r71.h"
#include "miyako_movie_file_bridge_r80.h"

enum {
    MIYAKO_MOVIE_FILE_INVALID_R82 = -480,
    MIYAKO_MOVIE_FILE_BUSY_R82 = -481,
    MIYAKO_MOVIE_FILE_READ_R82 = -482,
    MIYAKO_MOVIE_FILE_PATH_R82 = -483,
    MIYAKO_MOVIE_FILE_DRIFT_R82 = -484
};

typedef struct {
    MiyakoChunkReaderR71 *source;
    MiyakoChunkReaderR71 snapshot;
    uint8_t *chunk_work, *request_work;
    size_t request_work_size;
} MiyakoMovieFileBindingR82;

typedef struct MiyakoMovieFileGuardR82 MiyakoMovieFileGuardR82;
struct MiyakoMovieFileGuardR82 {
    MiyakoMovieFileGuardR82 *self;
    MiyakoMovieFileBindingR82 binding;
    uint8_t binding_sha256[32];
    unsigned ready, lock, open;
    int fault;
};

/* This private CPU/ARM candidate retains the provisional r80 callback SHAPE
 * and values (open=1, full read=0, close=0). The actual AvPlayer return-value,
 * EOF/zero-length/large-request and threading contracts are NOT established.
 * Do not install this into a player until those contracts are evidenced.
 *
 * Borrow source/catalog/work for the whole lifetime; keep them immutable and
 * exclusively owned by this guard while callbacks run. Caller retains fds.
 * Every complete <=64KiB request is staged and published only after post-read
 * binding/reader/catalog checks. A concurrent or reentrant callback fails
 * closed. Contention before the read's atomic publication commit latches BUSY
 * and cancels that read; contention after the commit rejects only the new call.
 * This is rejection under contention, not a player-compatible async service.
 * Close consumes only the logical borrow, including after a latched fault.
 * Init/retirement remain externally serialized; never copy or reset a live
 * object. General unsynchronized writes into its memory are outside contract.
 * Catalog SHA is checked before and after every read; its CPU cost has not
 * been accepted as a Vita frame-time or RAM budget.
 */
int miyako_movie_file_guard_init_r82(MiyakoMovieFileGuardR82 *guard,
    MiyakoChunkReaderR71 *source, uint8_t *chunk_work, uint8_t *request_work,
    size_t request_work_size);
int miyako_movie_file_guard_replacement_r82(MiyakoMovieFileGuardR82 *guard,
    MiyakoMovieFileReplacementR80 *replacement);
int miyako_movie_file_guard_observe_r82(MiyakoMovieFileGuardR82 *guard,
    unsigned *open, int *fault);
#endif
