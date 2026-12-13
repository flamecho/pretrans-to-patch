#include "miyako_prepared_audio_r79.h"
#include "miyako_bootstrap.h"
#include "miyako_resample.h"
#include "miyako_identity_sha256_r52.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct MiyakoPreparedAudioR79 {
    struct MiyakoPreparedAudioR79 *self;
    MiyakoChunkReaderR71 source;
    MiyakoVerifiedPcmR72 stream;
    MiyakoPreparedAudioInfoR79 info;
    uint8_t *work, *decoded;
    uint32_t position;
    unsigned busy;
    int fault;
};
static int overlap(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    if (x > UINTPTR_MAX - an || y > UINTPTR_MAX - bn) return 1;
    return an && bn && x < y + bn && y < x + an;
}
static void digest(const uint8_t *p, size_t n, uint8_t output[32])
{
    MiyakoIdentitySha256R52 h;
    miyako_identity_sha256_init_r52(&h); miyako_identity_sha256_add_r52(&h, p, n); miyako_identity_sha256_end_r52(&h, output);
}
static int aliases(const MiyakoPreparedAudioR79 *a, const void *p, size_t n)
{
    return overlap(a, sizeof(*a), p, n) || overlap(a->work, a->work ? 196608 : 0, p, n) ||
        overlap(a->decoded, a->info.resident_pcm_bytes, p, n) ||
        overlap(a->source.catalog.wire, a->source.catalog.size, p, n);
}
void miyako_prepared_audio_dispose_r79(MiyakoPreparedAudioR79 **audio)
{
    if (!audio || !*audio || (*audio)->self != *audio || (*audio)->busy || aliases(*audio, audio, sizeof(*audio))) return;
    free((*audio)->decoded); free((*audio)->work); free(*audio); *audio = NULL;
}
static int preload(MiyakoPreparedAudioR79 *a, int voice, MiyakoMediaInflateR72 inflate,
    void *inflate_user, const char *key)
{
    uint8_t *raw = NULL; MiyakoPcm pcm = {0}; int result = 0;
    if (voice) result = miyako_verified_voice_load_r72(&a->source, key, inflate, inflate_user,
        a->work, 196608, &raw, &pcm);
    else {
        result = miyako_verified_pcm_open_r72(&a->source, 0, a->work, 196608, &a->stream);
        pcm = a->stream.pcm;
        if (!result && pcm.data_bytes > 16u * 1024u * 1024u) result = MIYAKO_PREPARED_FORMAT_R79;
        if (!result) { raw = malloc(pcm.data_bytes); if (!raw) result = MIYAKO_PREPARED_MEMORY_R79; }
        for (size_t done = 0; !result && done < pcm.data_bytes;) {
            size_t frames = (pcm.data_bytes - done) / pcm.block_align, got = 0;
            if (frames > 65536 / pcm.block_align) frames = 65536 / pcm.block_align;
            int status = miyako_verified_pcm_read_r72(&a->stream, (int16_t *)(raw + done), frames, &got);
            if (status != 1 || frames != got) result = status < 0 ? status : MIYAKO_PREPARED_READ_R79;
            else done += got * pcm.block_align;
        }
    }
    if (!result && (!raw || !pcm.data_bytes || pcm.channels < 1 || pcm.channels > 2 || pcm.bits != 16 ||
        pcm.block_align != pcm.channels * 2 || pcm.data_bytes % pcm.block_align || pcm.sample_rate < 8000 ||
        pcm.sample_rate > 48000 || pcm.data_bytes > 16u * 1024u * 1024u)) result = MIYAKO_PREPARED_FORMAT_R79;
    if (!result) {
        digest(raw, pcm.data_bytes, a->info.original_pcm_sha256);
        size_t frames = pcm.data_bytes / pcm.block_align;
        size_t capacity = (size_t)(((uint64_t)frames * 48000 + pcm.sample_rate - 1) / pcm.sample_rate);
        if (capacity > 32u * 1024u * 1024u / pcm.block_align) result = MIYAKO_PREPARED_FORMAT_R79;
        else {
            a->decoded = malloc(capacity * pcm.block_align);
            if (!a->decoded) result = MIYAKO_PREPARED_MEMORY_R79;
            else {
                size_t written = 0;
                if (miyako_resample_48000((const int16_t *)raw, frames, pcm.channels, pcm.sample_rate,
                    (int16_t *)a->decoded, capacity, &written) || written != capacity) result = MIYAKO_PREPARED_FORMAT_R79;
                else {
                    a->info.resampled = pcm.sample_rate != 48000; pcm.sample_rate = 48000;
                    pcm.byte_rate = 48000 * pcm.block_align; pcm.data_bytes = (uint32_t)(capacity * pcm.block_align);
                    a->info.resident_pcm_bytes = pcm.data_bytes; a->info.pcm = pcm;
                }
            }
        }
    }
    free(raw);
    if (!result) { free(a->work); a->work = NULL; memset(&a->stream, 0, sizeof(a->stream)); }
    return result;
}
int miyako_prepared_audio_open_r79(const MiyakoInstallIdentityR64 *installation,
    const MiyakoChunkCatalogR71 *catalog, const uint8_t root[32], MiyakoAssetReadR70 read,
    void *read_user, int kind, const char *key, int loop, MiyakoMediaInflateR72 inflate,
    void *inflate_user, MiyakoPreparedAudioR79 **out)
{
    if (!installation || !catalog || !root || !read || !key || !out || *out || kind < 0 || kind > 2 ||
        (loop != 0 && loop != 1) || (kind != 0 && loop) || (kind == 2 && !inflate)) return MIYAKO_PREPARED_INVALID_R79;
    const char *end = memchr(key, 0, 128); if (!end || end == key) return MIYAKO_PREPARED_INVALID_R79;
    size_t length = (size_t)(end - key); char normalized[128], path[192];
    if (miyako_resource_key(normalized, sizeof(normalized), (const uint8_t *)key, length) || strcmp(key, normalized) ||
        overlap(out, sizeof(*out), key, length + 1) || overlap(out, sizeof(*out), installation, sizeof(*installation)) ||
        overlap(out, sizeof(*out), catalog, sizeof(*catalog)) || overlap(out, sizeof(*out), root, 32) ||
        overlap(out, sizeof(*out), installation->wire, installation->size) ||
        overlap(out, sizeof(*out), catalog->wire, catalog->size)) return MIYAKO_PREPARED_INVALID_R79;
    if (memcmp(root, installation->expected_root_sha256, 32) || memcmp(root, catalog->installation_root, 32))
        return MIYAKO_PREPARED_ROOT_R79;
    const char *prefix = kind == 0 ? "music/" : kind == 1 ? "se/" : "voice/";
    if (strncmp(key, prefix, strlen(prefix)) || !key[strlen(prefix)]) return MIYAKO_PREPARED_INVALID_R79;
    int n = kind == 2 ? snprintf(path, sizeof(path), "advdata/voice.dat") :
        snprintf(path, sizeof(path), "advdata/%s%s", key, kind == 0 ? ".pcm" : "");
    if (n < 0 || (size_t)n >= sizeof(path)) return MIYAKO_PREPARED_INVALID_R79;
    MiyakoPreparedAudioR79 *a = calloc(1, sizeof(*a)); if (!a) return MIYAKO_PREPARED_MEMORY_R79;
    a->self = a; a->info.kind = kind; a->info.loop = loop; memcpy(a->info.root, root, 32);
    int result = miyako_chunk_reader_init_r71(catalog, installation, path, read, read_user, &a->source);
    if (!result) { a->work = malloc(196608); if (!a->work) result = MIYAKO_PREPARED_MEMORY_R79; }
    if (!result && kind == 0) {
        result = miyako_verified_pcm_open_r72(&a->source, loop, a->work, 196608, &a->stream);
        if (!result) a->info.pcm = a->stream.pcm;
    } else if (!result) result = preload(a, kind == 2, inflate, inflate_user, key);
    if (!result && memcmp(root, a->info.root, 32)) result = MIYAKO_PREPARED_ROOT_R79;
    if (result) miyako_prepared_audio_dispose_r79(&a);
    else *out = a;
    return result;
}
int miyako_prepared_audio_info_r79(const MiyakoPreparedAudioR79 *a, MiyakoPreparedAudioInfoR79 *out)
{
    if (!a || a->self != a || a->busy || !out || aliases(a, out, sizeof(*out))) return MIYAKO_PREPARED_INVALID_R79;
    *out = a->info; return 0;
}
int miyako_prepared_audio_read_r79(MiyakoPreparedAudioR79 *a, int16_t *samples, size_t capacity, size_t *frames)
{
    if (!a || a->self != a || a->busy || !samples || !frames || !capacity || !a->info.pcm.block_align ||
        capacity > 65536 / a->info.pcm.block_align) return MIYAKO_PREPARED_INVALID_R79;
    size_t size = capacity * a->info.pcm.block_align;
    if (aliases(a, samples, size) || aliases(a, frames, sizeof(*frames)) || overlap(samples, size, frames, sizeof(*frames)))
        return MIYAKO_PREPARED_INVALID_R79;
    if (a->fault) return a->fault;
    a->busy = 1; int result;
    if (a->info.kind == 0) result = miyako_verified_pcm_read_r72(&a->stream, samples, capacity, frames);
    else {
        size_t bytes = a->info.pcm.data_bytes - a->position; if (bytes > size) bytes = size;
        memset(samples, 0, size); memcpy(samples, a->decoded + a->position, bytes);
        a->position += (uint32_t)bytes; *frames = bytes / a->info.pcm.block_align; result = bytes ? 1 : 0;
    }
    if (result < 0 && !a->fault) a->fault = result;
    a->busy = 0; return result;
}
