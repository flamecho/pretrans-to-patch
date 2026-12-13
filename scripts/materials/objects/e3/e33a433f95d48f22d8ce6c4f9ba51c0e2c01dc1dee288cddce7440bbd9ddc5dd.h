#ifndef MIYAKO_VERIFIED_ASSET_R70_H
#define MIYAKO_VERIFIED_ASSET_R70_H
#include "miyako_install_identity_r64.h"

enum {
    MIYAKO_ASSET_INVALID_R70 = -350,
    MIYAKO_ASSET_ROOT_R70 = -351,
    MIYAKO_ASSET_MEMORY_R70 = -352,
    MIYAKO_ASSET_IO_R70 = -353,
    MIYAKO_ASSET_CONTENT_R70 = -354,
    MIYAKO_ASSET_FORMAT_R70 = -355,
    MIYAKO_ASSET_DRIFT_R70 = -356
};

/* Read at an absolute offset, at most capacity bytes; short reads are allowed.
 * A successful zero count confirms EOF. The caller owns every file/fd even on
 * failure, and must retain an unconfirmed close using its existing owner.
 * No callback may change this loader, its manifest, or the supplied path.
 * There are no graphics, sound, clock, or asynchronous operations here. */
typedef int (*MiyakoAssetReadR70)(void *user, const char *canonical_path,
    uint64_t offset, uint8_t *destination, size_t capacity, size_t *count);

typedef struct {
    MiyakoInstallIdentityR64 installation;
    uint8_t pinned_root[32];
    MiyakoAssetReadR70 read;
    void *user;
    unsigned busy;
} MiyakoVerifiedAssetR70;

/* Only MES, the six font IMG files, and names.dat are supported here.
 * Outputs must initially be NULL/0 and are preserved on every failure.
 * At most one private payload (<=4 MiB) is allocated, read in <=64 KiB calls,
 * checked in full, and then parsed using the real title-specific readers.
 * Success transfers malloc ownership. VM/template/font/bootstrap views must
 * borrow THAT buffer, kept immutable and alive until all views are retired.
 * No later reopening or copying from an unverified source is authorized. */
int miyako_verified_asset_load_r70(MiyakoVerifiedAssetR70 *loader,
    const char *canonical_path, uint32_t kind, uint8_t **bytes, size_t *size);

/* Callback shape used by miyako_scene_bind_scripts. Only a canonical basename
 * without extension is accepted. Ownership transfers to the script cache. */
int miyako_verified_script_load_r70(void *loader, const char *key,
    uint8_t **bytes, size_t *size);
#endif
