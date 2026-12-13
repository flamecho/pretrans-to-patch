#include "miyako_chunk_source_r71.h"
#include "miyako_identity_sha256_r52.h"
#include <string.h>

static uint32_t get32(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint64_t get64(const uint8_t *p) { return get32(p) | (uint64_t)get32(p + 4) << 32; }

static int overlap(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    if (x > UINTPTR_MAX - an || y > UINTPTR_MAX - bn) return 1;
    return an && bn && x < y + bn && y < x + an;
}

static int zero(const uint8_t *p, size_t count)
{
    for (size_t i = 0; i < count; ++i) if (p[i]) return 0;
    return 1;
}

static void hash(const uint8_t *bytes, size_t size, uint8_t result[32])
{
    MiyakoIdentitySha256R52 state;
    miyako_identity_sha256_init_r52(&state);
    miyako_identity_sha256_add_r52(&state, bytes, size);
    miyako_identity_sha256_end_r52(&state, result);
}

static int path_valid(const char *path, uint32_t kind)
{
    const char *end = memchr(path, 0, 192);
    if (!end || end == path) return 0;
    size_t length = (size_t)(end - path), segment = 0;
    for (size_t i = 0; i <= length; ++i) {
        unsigned ch = (unsigned char)path[i];
        if (!ch || ch == '/') {
            if (!segment || (segment == 1 && path[i - 1] == '.') ||
                (segment == 2 && path[i - 1] == '.' && path[i - 2] == '.')) return 0;
            segment = 0;
        } else {
            if (!((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') ||
                ch == '_' || ch == '-' || ch == '.' || ch == ' ')) return 0;
            ++segment;
        }
    }
    if (kind == 8) return !strcmp(path, "port_media/movie/miyako.mp4");
    if (kind == 4) return !strcmp(path, "advdata/voice.dat");
    if (strncmp(path, "advdata/", 8)) return 0;
    const char *extension = strrchr(path, '.');
    return extension && ((kind == 5 && !strcmp(extension, ".pck")) ||
        (kind == 6 && !strcmp(extension, ".pcm")) || (kind == 7 && !strcmp(extension, ".wmv")));
}

int miyako_chunk_catalog_open_r71(const uint8_t *wire, size_t size,
    const uint8_t catalog_root[32], const uint8_t installation_root[32], MiyakoChunkCatalogR71 *output)
{
    uint8_t actual[32];
    MiyakoChunkCatalogR71 view = {0};
    if (!wire || !catalog_root || !installation_root || !output ||
        overlap(output, sizeof(*output), wire, size) || overlap(output, sizeof(*output), catalog_root, 32) ||
        overlap(output, sizeof(*output), installation_root, 32) ||
        overlap(catalog_root, 32, wire, size) || overlap(installation_root, 32, wire, size))
        return MIYAKO_CHUNK_INVALID_R71;
    if (size < 128 || memcmp(wire, "MYSKI071", 8) || get32(wire + 8) != 1 ||
        get32(wire + 12) != 128 || get32(wire + 16) != 256 || get64(wire + 24) != size ||
        get32(wire + 32) != MIYAKO_CHUNK_SIZE_R71 || get64(wire + 72) != 128 || !zero(wire + 88, 40))
        return MIYAKO_CHUNK_CORRUPT_R71;
    uint32_t count = get32(wire + 20), chunks = get32(wire + 36);
    if (!count || count > 8192 || !chunks || chunks > 131072 ||
        get64(wire + 80) != 128 + (size_t)count * 256 ||
        size != 128 + (size_t)count * 256 + (size_t)chunks * 32) return MIYAKO_CHUNK_CORRUPT_R71;
    hash(wire, size, actual);
    if (memcmp(actual, catalog_root, 32) || memcmp(wire + 40, installation_root, 32)) return MIYAKO_CHUNK_ROOT_R71;
    uint32_t next = 0;
    const char *previous = NULL;
    for (uint32_t i = 0; i < count; ++i) {
        const uint8_t *row = wire + 128 + (size_t)i * 256;
        uint64_t bytes = get64(row + 192);
        if (!path_valid((const char *)row, get32(row + 240))) return MIYAKO_CHUNK_CORRUPT_R71;
        size_t path_size = strlen((const char *)row);
        uint32_t number = get32(row + 236);
        if (!zero(row + path_size, 192 - path_size) || !bytes || bytes > 0x7fffffffu ||
            get32(row + 232) != next || number != (bytes + 65535) / 65536 ||
            next > chunks || number > chunks - next || !zero(row + 244, 12) ||
            (previous && strcmp(previous, (const char *)row) >= 0)) return MIYAKO_CHUNK_CORRUPT_R71;
        next += number;
        previous = (const char *)row;
    }
    if (next != chunks) return MIYAKO_CHUNK_CORRUPT_R71;
    view.wire = wire; view.size = size; view.count = count; view.chunks = chunks;
    memcpy(view.installation_root, installation_root, 32);
    memcpy(view.catalog_root, catalog_root, 32);
    *output = view;
    return 0;
}

int miyako_chunk_reader_init_r71(const MiyakoChunkCatalogR71 *catalog,
    const MiyakoInstallIdentityR64 *installation, const char *path,
    MiyakoAssetReadR70 read, void *user, MiyakoChunkReaderR71 *output)
{
    static const MiyakoChunkReaderR71 empty = {0};
    MiyakoChunkReaderR71 candidate = {0};
    if (!catalog || !installation || !path || !read || !output ||
        overlap(output, sizeof(*output), catalog, sizeof(*catalog)) ||
        overlap(output, sizeof(*output), catalog->wire, catalog->size) ||
        overlap(output, sizeof(*output), installation, sizeof(*installation)) ||
        overlap(output, sizeof(*output), installation->wire, installation->size) ||
        memcmp(output, &empty, sizeof(empty))) return MIYAKO_CHUNK_INVALID_R71;
    if (memcmp(catalog->installation_root, installation->expected_root_sha256, 32)) return MIYAKO_CHUNK_ROOT_R71;
    int result = miyako_chunk_catalog_open_r71(catalog->wire, catalog->size, catalog->catalog_root,
        installation->expected_root_sha256, &candidate.catalog);
    if (result) return result;
    if (miyako_install_find_r64(installation, path, &candidate.member)) return MIYAKO_CHUNK_ROOT_R71;
    if (!path_valid(path, candidate.member.kind)) return MIYAKO_CHUNK_INVALID_R71;
    uint32_t low = 0, high = candidate.catalog.count;
    while (low < high) {
        uint32_t mid = low + (high - low) / 2;
        const uint8_t *row = catalog->wire + 128 + (size_t)mid * 256;
        int compare = strcmp(path, (const char *)row);
        if (compare < 0) high = mid;
        else if (compare > 0) low = mid + 1;
        else {
            if (get64(row + 192) != candidate.member.bytes ||
                memcmp(row + 200, candidate.member.sha256, 32) || get32(row + 240) != candidate.member.kind)
                return MIYAKO_CHUNK_ROOT_R71;
            candidate.first_chunk = get32(row + 232);
            candidate.chunk_count = get32(row + 236);
            candidate.read = read; candidate.user = user; candidate.ready = 1;
            *output = candidate;
            return 0;
        }
    }
    return MIYAKO_CHUNK_MISSING_R71;
}

int miyako_chunk_read_at_r71(MiyakoChunkReaderR71 *reader, uint64_t offset,
    uint8_t *output, size_t capacity, size_t *count, uint8_t *work, size_t work_size)
{
    if (!reader || !output || !count || !work || !reader->read || !reader->ready || reader->busy ||
        !capacity || capacity > 65536 || work_size < 131072 || offset > reader->member.bytes ||
        overlap(output, capacity, count, sizeof(*count)) || overlap(output, capacity, work, work_size) ||
        overlap(output, capacity, reader, sizeof(*reader)) || overlap(count, sizeof(*count), reader, sizeof(*reader)) ||
        overlap(work, work_size, reader, sizeof(*reader)) || overlap(work, work_size, count, sizeof(*count)) ||
        overlap(output, capacity, reader->catalog.wire, reader->catalog.size) ||
        overlap(work, work_size, reader->catalog.wire, reader->catalog.size) ||
        overlap(count, sizeof(*count), reader->catalog.wire, reader->catalog.size)) return MIYAKO_CHUNK_INVALID_R71;
    if (reader->fault) return reader->fault;
    MiyakoChunkReaderR71 frozen = *reader;
    reader->busy = frozen.busy = 1;
    size_t wanted = capacity;
    if (reader->member.bytes - offset < wanted) wanted = (size_t)(reader->member.bytes - offset);
    size_t done = 0;
    int result = 0;
    while (done < wanted) {
        uint64_t absolute = offset + done, chunk = absolute / 65536, start = chunk * 65536;
        size_t length = frozen.member.bytes - start < 65536 ? (size_t)(frozen.member.bytes - start) : 65536;
        size_t have = 0;
        while (have < length) {
            size_t got = 0, request = length - have;
            int status = frozen.read(frozen.user, frozen.member.path, start + have, work + have, request, &got);
            if (memcmp(reader, &frozen, sizeof(frozen))) { result = MIYAKO_CHUNK_DRIFT_R71; goto done; }
            if (status || got > request) { result = MIYAKO_CHUNK_IO_R71; goto done; }
            if (!got) { result = MIYAKO_CHUNK_CONTENT_R71; goto done; }
            have += got;
        }
        uint8_t actual[32];
        hash(work, length, actual);
        const uint8_t *expected = frozen.catalog.wire + 128 + (size_t)frozen.catalog.count * 256 +
            ((size_t)frozen.first_chunk + (size_t)chunk) * 32;
        if (memcmp(actual, expected, 32)) { result = MIYAKO_CHUNK_CONTENT_R71; goto done; }
        size_t inner = (size_t)(absolute - start), copy = length - inner;
        if (copy > wanted - done) copy = wanted - done;
        memcpy(work + 65536 + done, work + inner, copy);
        done += copy;
    }
    memcpy(output, work + 65536, wanted);
    *count = wanted;
done:
    if (result && !reader->fault) reader->fault = result;
    reader->busy = 0;
    return result;
}
