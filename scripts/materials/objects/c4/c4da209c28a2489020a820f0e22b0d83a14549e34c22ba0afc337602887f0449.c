#include "miyako_verified_asset_r70.h"
#include "miyako_formats.h"
#include "miyako_bootstrap.h"
#include <stdlib.h>
#include <string.h>

static int overlap(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    if (x > UINTPTR_MAX - an || y > UINTPTR_MAX - bn) return 1;
    return an && bn && x < y + bn && y < x + an;
}

static int supported(const char *path, uint32_t kind)
{
    size_t length = strlen(path);
    if (kind == 1) {
        if (strncmp(path, "advdata/mes/", 12) || length < 17 ||
            strcmp(path + length - 4, ".mes")) return 0;
        for (size_t i = 12; i < length - 4; ++i)
            if (!((path[i] >= 'a' && path[i] <= 'z') ||
                (path[i] >= '0' && path[i] <= '9') || path[i] == '_')) return 0;
        return 1;
    }
    if (kind == 3) return length == 21 && !strncmp(path, "advdata/grp/font", 16) &&
        path[16] >= '0' && path[16] <= '5' && !strcmp(path + 17, ".img");
    return kind == 4 && !strcmp(path, "advdata/dat/names.dat");
}

int miyako_verified_asset_load_r70(MiyakoVerifiedAssetR70 *loader,
    const char *path, uint32_t kind, uint8_t **bytes, size_t *size)
{
    MiyakoVerifiedAssetR70 frozen;
    MiyakoInstallMemberR64 member;
    uint8_t *payload = NULL;
    int result = MIYAKO_ASSET_INVALID_R70;
    if (!loader || !path || !bytes || !size || !loader->read || loader->busy) return result;
    const char *end = memchr(path, 0, MIYAKO_INSTALL_PATH_R64);
    if (!end) return result;
    size_t path_bytes = (size_t)(end - path) + 1;
    if (overlap(bytes, sizeof(*bytes), size, sizeof(*size)) ||
        overlap(bytes, sizeof(*bytes), loader, sizeof(*loader)) ||
        overlap(size, sizeof(*size), loader, sizeof(*loader)) ||
        overlap(bytes, sizeof(*bytes), path, path_bytes) || overlap(size, sizeof(*size), path, path_bytes) ||
        overlap(bytes, sizeof(*bytes), loader->installation.wire, loader->installation.size) ||
        overlap(size, sizeof(*size), loader->installation.wire, loader->installation.size)) return result;
    if (*bytes || *size || !supported(path, kind)) return result;
    frozen = *loader;
    if (memcmp(frozen.pinned_root, frozen.installation.expected_root_sha256, 32)) return MIYAKO_ASSET_ROOT_R70;
    if (miyako_install_find_r64(&frozen.installation, path, &member) || member.kind != kind)
        return MIYAKO_ASSET_ROOT_R70;
    if (member.bytes > 4u * 1024u * 1024u || !member.bytes) return MIYAKO_ASSET_INVALID_R70;
    loader->busy = 1;
    frozen.busy = 1;
    payload = malloc((size_t)member.bytes);
    if (!payload) { result = MIYAKO_ASSET_MEMORY_R70; goto done; }
    size_t offset = 0;
    while (offset < member.bytes) {
        size_t request = (size_t)member.bytes - offset, got = 0;
        if (request > 65536) request = 65536;
        int status = frozen.read(frozen.user, member.path, offset, payload + offset, request, &got);
        if (memcmp(loader, &frozen, sizeof(frozen))) { result = MIYAKO_ASSET_DRIFT_R70; goto done; }
        if (status || got > request) { result = MIYAKO_ASSET_IO_R70; goto done; }
        if (!got) { result = MIYAKO_ASSET_CONTENT_R70; goto done; }
        offset += got;
    }
    uint8_t extra = 0;
    size_t count = 0;
    int status = frozen.read(frozen.user, member.path, member.bytes, &extra, 1, &count);
    if (memcmp(loader, &frozen, sizeof(frozen))) { result = MIYAKO_ASSET_DRIFT_R70; goto done; }
    if (status || count > 1) { result = MIYAKO_ASSET_IO_R70; goto done; }
    if (count || miyako_install_verify_bytes_r64(&frozen.installation, member.path, payload, offset)) {
        result = MIYAKO_ASSET_CONTENT_R70; goto done;
    }
    result = MIYAKO_ASSET_FORMAT_R70;
    if (kind == 1) {
        MiyakoMes mes;
        uint32_t counts[256];
        if (miyako_mes_open(&mes, payload, offset) || miyako_mes_validate(&mes, counts)) goto done;
    } else if (kind == 3) {
        if (offset != 2986568) goto done;
    } else {
        MiyakoBootstrap bootstrap;
        if (miyako_bootstrap_open(&bootstrap, payload, offset)) goto done;
    }
    *bytes = payload;
    *size = offset;
    payload = NULL;
    result = 0;
done:
    free(payload);
    loader->busy = 0;
    return result;
}

int miyako_verified_script_load_r70(void *loader, const char *key,
    uint8_t **bytes, size_t *size)
{
    char path[MIYAKO_INSTALL_PATH_R64] = "advdata/mes/";
    if (!key) return MIYAKO_ASSET_INVALID_R70;
    const char *end = memchr(key, 0, 128);
    if (!end || end == key) return MIYAKO_ASSET_INVALID_R70;
    size_t length = (size_t)(end - key);
    for (size_t i = 0; i < length; ++i)
        if (!((key[i] >= 'a' && key[i] <= 'z') || (key[i] >= '0' && key[i] <= '9') || key[i] == '_'))
            return MIYAKO_ASSET_INVALID_R70;
    memcpy(path + 12, key, length);
    memcpy(path + 12 + length, ".mes", 5);
    return miyako_verified_asset_load_r70(loader, path, 1, bytes, size);
}
