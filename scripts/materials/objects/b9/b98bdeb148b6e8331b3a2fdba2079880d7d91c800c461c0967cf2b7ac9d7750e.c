#include "miyako_movie_file_bridge_r80.h"
#include <string.h>

static int overlap(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    if (x > UINTPTR_MAX - an || y > UINTPTR_MAX - bn) return 1;
    return an && bn && x < y + bn && y < x + an;
}
static int accepted(const char *filename)
{
    return filename && (!strcmp(filename, "port_media/movie/miyako.mp4") ||
        !strcmp(filename, "miyako.mp4") || !strcmp(filename, "movie/miyako.wmv"));
}
static MiyakoMovieFileBridgeR80 *from(void *object)
{
    MiyakoMovieFileBridgeR80 *bridge = object;
    return bridge && bridge->self == bridge ? bridge : NULL;
}
static int open_file(void *object, const char *filename)
{
    MiyakoMovieFileBridgeR80 *bridge = from(object);
    if (!bridge || !accepted(filename) || bridge->fault || bridge->busy || bridge->open || !bridge->source ||
        bridge->source->member.kind != 8 || strcmp(bridge->source->member.path, "port_media/movie/miyako.mp4")) return MIYAKO_MOVIE_FILE_PATH_R80;
    bridge->open = 1; bridge->handle = 1; return bridge->handle;
}
static int close_file(void *object)
{
    MiyakoMovieFileBridgeR80 *bridge = from(object);
    if (!bridge || bridge->busy) return MIYAKO_MOVIE_FILE_BUSY_R80;
    if (!bridge->open || bridge->handle != 1) return MIYAKO_MOVIE_FILE_INVALID_R80;
    bridge->open = 0; bridge->handle = -1; return 0;
}
static int read_offset(void *object, uint8_t *buffer, uint64_t position, uint32_t length)
{
    MiyakoMovieFileBridgeR80 *bridge = from(object);
    if (!bridge || !bridge->open || bridge->handle != 1 || bridge->busy || !buffer ||
        !length || length > MIYAKO_MOVIE_FILE_MAX_READ_R80 || position > bridge->size ||
        length > bridge->size - position || overlap(buffer, length, bridge, sizeof(*bridge)) ||
        overlap(buffer, length, bridge->chunk_work, MIYAKO_CHUNK_WORK_R71) ||
        overlap(buffer, length, bridge->request_work, bridge->request_work_size)) return MIYAKO_MOVIE_FILE_INVALID_R80;
    bridge->busy = 1;
    size_t got = 0;
    int result = miyako_chunk_read_at_r71(bridge->source, position, bridge->request_work, length,
        &got, bridge->chunk_work, MIYAKO_CHUNK_WORK_R71);
    if (!result && got != length) result = MIYAKO_MOVIE_FILE_READ_R80;
    if (!result) memcpy(buffer, bridge->request_work, length);
    bridge->busy = 0;
    if (result) { bridge->fault = result; return MIYAKO_MOVIE_FILE_READ_R80; }
    return 0;
}
static uint64_t size_file(void *object)
{
    MiyakoMovieFileBridgeR80 *bridge = from(object);
    if (!bridge || bridge->fault || !bridge->source || !bridge->open || bridge->handle != 1) return 0;
    return bridge->size;
}
int miyako_movie_file_bridge_init_r80(MiyakoMovieFileBridgeR80 *bridge,
    MiyakoChunkReaderR71 *source, uint8_t *chunk_work, uint8_t *request_work, size_t request_work_size)
{
    if (!bridge || bridge->self || !source || source->ready != 1 || source->fault || source->member.kind != 8 ||
        strcmp(source->member.path, "port_media/movie/miyako.mp4") || !chunk_work || !request_work ||
        request_work_size < MIYAKO_MOVIE_FILE_MAX_READ_R80 || overlap(bridge, sizeof(*bridge), source, sizeof(*source)) ||
        overlap(bridge, sizeof(*bridge), chunk_work, MIYAKO_CHUNK_WORK_R71) ||
        overlap(bridge, sizeof(*bridge), request_work, request_work_size) || overlap(chunk_work, MIYAKO_CHUNK_WORK_R71, request_work, request_work_size)) return MIYAKO_MOVIE_FILE_INVALID_R80;
    memset(bridge, 0, sizeof(*bridge)); bridge->self = bridge; bridge->source = source;
    bridge->chunk_work = chunk_work; bridge->request_work = request_work; bridge->request_work_size = request_work_size;
    bridge->size = source->member.bytes; bridge->handle = -1; return 0;
}
int miyako_movie_file_bridge_replacement_r80(MiyakoMovieFileBridgeR80 *bridge,
    MiyakoMovieFileReplacementR80 *replacement)
{
    if (!from(bridge) || !replacement || overlap(bridge, sizeof(*bridge), replacement, sizeof(*replacement))) return MIYAKO_MOVIE_FILE_INVALID_R80;
    MiyakoMovieFileReplacementR80 candidate = {bridge, open_file, close_file, read_offset, size_file};
    *replacement = candidate; return 0;
}
int miyako_movie_file_bridge_observe_r80(const MiyakoMovieFileBridgeR80 *bridge, unsigned *open, int *fault)
{
    if (!bridge || bridge->self != bridge || !open || !fault || overlap(bridge, sizeof(*bridge), open, sizeof(*open)) || overlap(bridge, sizeof(*bridge), fault, sizeof(*fault))) return MIYAKO_MOVIE_FILE_INVALID_R80;
    *open = bridge->open; *fault = bridge->fault; return 0;
}
