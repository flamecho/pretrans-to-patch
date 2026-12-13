#include "miyako_verified_media_r72.h"
#include "miyako_xpcm.h"
#include "miyako_identity_sha256_r52.h"
#include <stdlib.h>
#include <string.h>

static int overlap(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    if (x > UINTPTR_MAX - an || y > UINTPTR_MAX - bn) return 1;
    return an && bn && x < y + bn && y < x + an;
}

static uint32_t get32(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static void hash(const uint8_t *p, size_t n, uint8_t out[32])
{
    MiyakoIdentitySha256R52 state;
    miyako_identity_sha256_init_r52(&state);
    miyako_identity_sha256_add_r52(&state, p, n);
    miyako_identity_sha256_end_r52(&state, out);
}

static int source_work(const MiyakoChunkReaderR71 *source, const uint8_t *work, size_t size)
{
    return source && source->ready == 1 && !source->busy && !source->fault && work && size >= 131072 &&
        !overlap(work, size, source, sizeof(*source)) && !overlap(work, size, source->catalog.wire, source->catalog.size);
}

static int read_exact(MiyakoChunkReaderR71 *source, uint64_t offset,
    uint8_t *output, size_t size, uint8_t *work, size_t work_size)
{
    for (size_t done = 0; done < size;) {
        size_t request = size - done, got = 0;
        if (request > 65536) request = 65536;
        int result = miyako_chunk_read_at_r71(source, offset + done, output + done, request, &got, work, work_size);
        if (result) return result;
        if (got != request) return MIYAKO_MEDIA_FORMAT_R72;
        done += got;
    }
    return 0;
}

int miyako_verified_pcm_open_r72(MiyakoChunkReaderR71 *source, int loop,
    uint8_t *work, size_t work_size, MiyakoVerifiedPcmR72 *output)
{
    static const MiyakoVerifiedPcmR72 empty = {0};
    MiyakoVerifiedPcmR72 candidate = {0};
    uint8_t header[28];
    if (!source_work(source, work, work_size) || work_size < MIYAKO_MEDIA_WORK_R72 ||
        !output || (loop != 0 && loop != 1) || source->member.kind != 6 ||
        overlap(output, sizeof(*output), work, work_size) || overlap(output, sizeof(*output), source, sizeof(*source)) ||
        overlap(output, sizeof(*output), source->catalog.wire, source->catalog.size) ||
        memcmp(output, &empty, sizeof(empty))) return MIYAKO_MEDIA_INVALID_R72;
    int result = read_exact(source, 0, header, sizeof(header), work, 131072);
    if (result) return result;
    if (miyako_pcm_header(&candidate.pcm, header, 28, (size_t)source->member.bytes)) return MIYAKO_MEDIA_FORMAT_R72;
    candidate.source = source; candidate.work = work; candidate.work_size = work_size;
    candidate.loop = loop; candidate.ready = 1;
    *output = candidate;
    return 0;
}

int miyako_verified_pcm_read_r72(MiyakoVerifiedPcmR72 *stream, int16_t *samples,
    size_t capacity_frames, size_t *frames)
{
    if (!stream || !stream->ready || stream->busy || !samples || !frames ||
        !stream->source || !stream->work || stream->work_size < MIYAKO_MEDIA_WORK_R72 ||
        !capacity_frames || !stream->pcm.block_align || capacity_frames > 65536 / stream->pcm.block_align ||
        stream->position > stream->pcm.data_bytes) return MIYAKO_MEDIA_INVALID_R72;
    size_t capacity = capacity_frames * stream->pcm.block_align;
    if (overlap(samples, capacity, frames, sizeof(*frames)) || overlap(samples, capacity, stream, sizeof(*stream)) ||
        overlap(samples, capacity, stream->source, sizeof(*stream->source)) ||
        overlap(samples, capacity, stream->work, stream->work_size) ||
        overlap(samples, capacity, stream->source->catalog.wire, stream->source->catalog.size) ||
        overlap(frames, sizeof(*frames), stream, sizeof(*stream)) ||
        overlap(frames, sizeof(*frames), stream->source, sizeof(*stream->source)) ||
        overlap(frames, sizeof(*frames), stream->work, stream->work_size) ||
        overlap(frames, sizeof(*frames), stream->source->catalog.wire, stream->source->catalog.size))
        return MIYAKO_MEDIA_INVALID_R72;
    MiyakoVerifiedPcmR72 frozen = *stream;
    stream->busy = frozen.busy = 1;
    uint8_t *stage = frozen.work + 131072;
    memset(stage, 0, capacity);
    uint32_t position = frozen.position;
    size_t done = 0;
    int result = 0;
    while (done < capacity) {
        if (position == frozen.pcm.data_bytes) {
            if (!frozen.loop) break;
            position = 0;
        }
        size_t request = frozen.pcm.data_bytes - position;
        if (request > capacity - done) request = capacity - done;
        result = read_exact(frozen.source, 28 + position, stage + done, request, frozen.work, 131072);
        if (result) goto finish;
        if (memcmp(stream, &frozen, sizeof(frozen))) { result = MIYAKO_MEDIA_DRIFT_R72; goto finish; }
        position += (uint32_t)request; done += request;
    }
    memcpy(samples, stage, capacity);
    *frames = done / frozen.pcm.block_align;
    stream->position = position;
    result = done ? 1 : 0;
finish:
    stream->busy = 0;
    return result;
}

int miyako_verified_voice_load_r72(MiyakoChunkReaderR71 *source, const char *key,
    MiyakoMediaInflateR72 inflate, void *inflate_user, uint8_t *work, size_t work_size,
    uint8_t **pcm, MiyakoPcm *metadata)
{
    uint8_t first[4], header[32], before[32], after[32];
    uint8_t *index = NULL, *packed = NULL, *encoded = NULL, *output = NULL;
    MiyakoPcm candidate;
    if (!source_work(source, work, work_size) || source->member.kind != 4 ||
        strcmp(source->member.path, "advdata/voice.dat") || !key || !inflate || !pcm || !metadata || *pcm)
        return MIYAKO_MEDIA_INVALID_R72;
    const char *end = memchr(key, 0, 188);
    if (!end || end == key) return MIYAKO_MEDIA_INVALID_R72;
    size_t key_size = (size_t)(end - key) + 1;
    if (overlap(pcm, sizeof(*pcm), metadata, sizeof(*metadata)) ||
        overlap(pcm, sizeof(*pcm), source, sizeof(*source)) || overlap(metadata, sizeof(*metadata), source, sizeof(*source)) ||
        overlap(pcm, sizeof(*pcm), work, work_size) || overlap(metadata, sizeof(*metadata), work, work_size) ||
        overlap(pcm, sizeof(*pcm), source->catalog.wire, source->catalog.size) ||
        overlap(metadata, sizeof(*metadata), source->catalog.wire, source->catalog.size) ||
        overlap(key, key_size, work, work_size) || overlap(key, key_size, pcm, sizeof(*pcm)) ||
        overlap(key, key_size, metadata, sizeof(*metadata))) return MIYAKO_MEDIA_INVALID_R72;
    char requested[188];
    memcpy(requested, key, key_size);
    int result = read_exact(source, 0, first, sizeof(first), work, 131072);
    if (result) goto done;
    uint32_t count = get32(first);
    if (!count || count > (1024u * 1024u - 4) / 64) { result = MIYAKO_MEDIA_FORMAT_R72; goto done; }
    size_t index_size = 4 + (size_t)count * 64;
    index = malloc(index_size);
    if (!index) { result = MIYAKO_MEDIA_MEMORY_R72; goto done; }
    result = read_exact(source, 0, index, index_size, work, 131072);
    if (result) goto done;
    size_t offset, length;
    if (miyako_voice_find(index, index_size, (size_t)source->member.bytes, requested, &offset, &length)) {
        result = MIYAKO_MEDIA_FORMAT_R72; goto done;
    }
    result = read_exact(source, offset, header, sizeof(header), work, 131072);
    if (result) goto done;
    uint32_t packed_size;
    unsigned extra;
    if (miyako_xpcm3_header(&candidate, header, sizeof(header), length, &packed_size, &extra) ||
        packed_size > 1024u * 1024u) { result = MIYAKO_MEDIA_FORMAT_R72; goto done; }
    size_t encoded_size = ((candidate.data_bytes / 2 + 4063) / 4064) * 8192;
    if (encoded_size > 32u * 1024u * 1024u) { result = MIYAKO_MEDIA_FORMAT_R72; goto done; }
    packed = malloc(packed_size); encoded = malloc(encoded_size); output = malloc(candidate.data_bytes);
    if (!packed || !encoded || !output) { result = MIYAKO_MEDIA_MEMORY_R72; goto done; }
    result = read_exact(source, offset + 32, packed, packed_size, work, 131072);
    if (result) goto done;
    hash(packed, packed_size, before);
    source->busy = 1;
    MiyakoChunkReaderR71 frozen = *source;
    result = inflate(inflate_user, packed, packed_size, encoded, encoded_size);
    hash(packed, packed_size, after);
    int drift = memcmp(source, &frozen, sizeof(frozen)) || memcmp(before, after, 32);
    source->busy = 0;
    if (drift) {
        result = MIYAKO_MEDIA_DRIFT_R72; goto done;
    }
    if (result || miyako_xpcm_transform(encoded, encoded_size, output, candidate.data_bytes, extra)) {
        result = MIYAKO_MEDIA_DECODE_R72; goto done;
    }
    *pcm = output; *metadata = candidate;
    output = NULL; result = 0;
done:
    free(index); free(packed); free(encoded); free(output);
    return result;
}
