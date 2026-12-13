#ifndef MIYAKO_VERIFIED_MEDIA_R72_H
#define MIYAKO_VERIFIED_MEDIA_R72_H
#include "miyako_chunk_source_r71.h"
#include "miyako_formats.h"

enum {
    MIYAKO_MEDIA_WORK_R72 = 196608,
    MIYAKO_MEDIA_INVALID_R72 = -370,
    MIYAKO_MEDIA_FORMAT_R72 = -371,
    MIYAKO_MEDIA_MEMORY_R72 = -372,
    MIYAKO_MEDIA_DECODE_R72 = -373,
    MIYAKO_MEDIA_DRIFT_R72 = -374
};

typedef struct {
    MiyakoChunkReaderR71 *source;
    MiyakoPcm pcm;
    uint8_t *work;
    size_t work_size;
    uint32_t position;
    int loop;
    unsigned ready, busy;
} MiyakoVerifiedPcmR72;

/* No fopen, thread, port, audio playback, allocation, or fd ownership. Source
 * and work belong to caller and must outlive the stream. Work is 192 KiB.
 * Empty output required. Header bytes come through the authenticated reader. */
int miyako_verified_pcm_open_r72(MiyakoChunkReaderR71 *source, int loop,
    uint8_t *work, size_t work_size, MiyakoVerifiedPcmR72 *output);

/* Actual PCM sample bytes, loop wrapping and final zero-padding. Same results
 * as the original PCM stream's logical reads, with capacity*block_align
 * <=64 KiB. Returns1 data/0 EOF/negative error. A complete request is staged;
 * any error leaves samples, frame count and position unchanged. */
int miyako_verified_pcm_read_r72(MiyakoVerifiedPcmR72 *stream, int16_t *samples,
    size_t capacity_frames, size_t *frames);

/* Inflate into this exact preallocated output, consume the entire input and
 * produce exactly output_size. The ARM implementation uses real SDK zlib;
 * CPU checking may explicitly supply Python zlib. Input and metadata remain
 * immutable. No callback may start media or reenter this load. */
typedef int (*MiyakoMediaInflateR72)(void *user, const uint8_t *input, size_t input_size,
    uint8_t *output, size_t output_size);

/* Genuine VOICE.DAT index and packed member ranges are authenticated through
 * r71 before the native index/header and exact XPCM transform consume them.
 * Private index <=1 MiB, packed member <=1 MiB, encoded/PCM <=32/16 MiB.
 * These are separate bounds, NOT a total RAM budget. No whole archive buffer.
 * Empty PCM required; errors preserve both outputs and release local buffers.
 * Caller owns source/fd/work, success transfers malloc ownership of PCM. */
int miyako_verified_voice_load_r72(MiyakoChunkReaderR71 *source, const char *key,
    MiyakoMediaInflateR72 inflate, void *inflate_user, uint8_t *work, size_t work_size,
    uint8_t **pcm, MiyakoPcm *metadata);

/* Real SDK-zlib adapter; CPU tests do not claim to execute this ARM object. */
int miyako_verified_inflate_zlib_r72(void *user, const uint8_t *input, size_t input_size,
    uint8_t *output, size_t output_size);
#endif
