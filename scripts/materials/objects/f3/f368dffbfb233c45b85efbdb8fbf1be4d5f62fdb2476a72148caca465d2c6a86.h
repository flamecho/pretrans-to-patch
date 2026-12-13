#ifndef MIYAKO_CHUNK_SOURCE_R71_H
#define MIYAKO_CHUNK_SOURCE_R71_H
#include "miyako_install_identity_r64.h"
#include "miyako_verified_asset_r70.h"

enum {
    MIYAKO_CHUNK_SIZE_R71 = 65536,
    MIYAKO_CHUNK_WORK_R71 = 131072,
    MIYAKO_CHUNK_INVALID_R71 = -360,
    MIYAKO_CHUNK_ROOT_R71 = -361,
    MIYAKO_CHUNK_CORRUPT_R71 = -362,
    MIYAKO_CHUNK_MISSING_R71 = -363,
    MIYAKO_CHUNK_IO_R71 = -364,
    MIYAKO_CHUNK_CONTENT_R71 = -365,
    MIYAKO_CHUNK_DRIFT_R71 = -366
};

/* Both metadata wires are caller-owned and immutable for all readers' lives.
 * expected_catalog_root comes from trusted external configuration, separately
 * from the complete r64 installation root. Neither is taken from this file. */
typedef struct {
    const uint8_t *wire;
    size_t size;
    uint32_t count, chunks;
    uint8_t installation_root[32], catalog_root[32];
} MiyakoChunkCatalogR71;

typedef struct {
    MiyakoChunkCatalogR71 catalog;
    MiyakoInstallMemberR64 member;
    uint32_t first_chunk, chunk_count;
    MiyakoAssetReadR70 read;
    void *user;
    unsigned busy, ready;
    int fault;
} MiyakoChunkReaderR71;

int miyako_chunk_catalog_open_r71(const uint8_t *wire, size_t size,
    const uint8_t expected_catalog_root[32], const uint8_t expected_installation_root[32],
    MiyakoChunkCatalogR71 *output);

/* Rechecks catalog and r64 identity, crosschecks the selected original file's
 * FULL length/hash/kind, and retains borrowed immutable metadata only.
 * Empty output required. No heap or file/descriptor ownership. */
int miyako_chunk_reader_init_r71(const MiyakoChunkCatalogR71 *catalog,
    const MiyakoInstallIdentityR64 *installation, const char *canonical_path,
    MiyakoAssetReadR70 read, void *user, MiyakoChunkReaderR71 *output);

/* Random access into the authenticated ORIGINAL logical file. One request is
 * <=64 KiB; a caller-supplied 128 KiB work area holds one complete aligned
 * chunk and a private result. Each contributing chunk is read/hash-checked
 * BEFORE any output bytes are published. Short reads are assembled. No
 * unverified prefix escapes if the second chunk fails. Output/count remain
 * unchanged on error. I/O/content/metadata drift latch the first error.
 * No whole-archive allocation and no validation-then-reopen shortcut.
 * Only consumed ranges are authenticated: physical trailing bytes, unread
 * ranges, later reads and underlying filesystem snapshots are not promised.
 * This is not an AvPlayer/file hook until an actual adapter uses these bytes. */
int miyako_chunk_read_at_r71(MiyakoChunkReaderR71 *reader, uint64_t offset,
    uint8_t *output, size_t capacity, size_t *count, uint8_t *work, size_t work_size);
#endif
