#ifndef MIYAKO_PREPARED_AUDIO_R79_H
#define MIYAKO_PREPARED_AUDIO_R79_H
#include "miyako_verified_media_r72.h"

enum {
    MIYAKO_PREPARED_BGM_R79 = 0, MIYAKO_PREPARED_SE_R79 = 1, MIYAKO_PREPARED_VOICE_R79 = 2,
    MIYAKO_PREPARED_INVALID_R79 = -440, MIYAKO_PREPARED_MEMORY_R79 = -441,
    MIYAKO_PREPARED_ROOT_R79 = -442, MIYAKO_PREPARED_FORMAT_R79 = -443,
    MIYAKO_PREPARED_READ_R79 = -444
};
typedef struct MiyakoPreparedAudioR79 MiyakoPreparedAudioR79;
typedef struct {
    MiyakoPcm pcm;
    uint8_t root[32], original_pcm_sha256[32];
    uint64_t resident_pcm_bytes;
    int kind, loop, resampled;
} MiyakoPreparedAudioInfoR79;

/* Produce owned data for a future transport, without SDK/threads/ports/sound.
 * Normal canonical controller keys: music/<name> appends .pcm; SE preserves
 * its existing suffix; voice uses original VOICE.DAT member normalization.
 * External full root must match BOTH identity and chunk catalog. All consumed
 * bytes are r71/r72 authenticated. BGM retains a private authenticated stream
 * and 192KiB work. SE/voice become owned 48kHz PCM using original resampler.
 * Original PCM<=16MiB and resampled<=32MiB, not total/peak RAM bounds.
 * Metadata/catalog and read user remain borrowed until disposal, no fd owned.
 * Empty *output required. Failures never publish a partial owner or close the
 * caller's files. This is resource preparation, NOT saved-intent replay policy.
 */
int miyako_prepared_audio_open_r79(const MiyakoInstallIdentityR64 *installation,
    const MiyakoChunkCatalogR71 *catalog, const uint8_t root[32], MiyakoAssetReadR70 read,
    void *read_user, int kind, const char *key, int loop, MiyakoMediaInflateR72 inflate,
    void *inflate_user, MiyakoPreparedAudioR79 **output);
int miyako_prepared_audio_info_r79(const MiyakoPreparedAudioR79 *audio, MiyakoPreparedAudioInfoR79 *output);
/* Same 1024-frame worker-friendly reads, max 64KiB. Failure preserves the
 * destination, frame count and cursor and latches a first read error.
 * One reader only: caller transfers ownership to a worker or retains it, never
 * both. This module has no thread join or port release authority. */
int miyako_prepared_audio_read_r79(MiyakoPreparedAudioR79 *audio, int16_t *samples,
    size_t capacity_frames, size_t *frames);
/* Only after no worker/callback can access this owner. Frees private heap,
 * clears caller pointer; does not close borrowed descriptors/metadata. */
void miyako_prepared_audio_dispose_r79(MiyakoPreparedAudioR79 **audio);
#endif
