#include "miyako_verified_media_r72.h"
#include <string.h>
#include <zlib.h>

int miyako_verified_inflate_zlib_r72(void *user, const uint8_t *input, size_t input_size,
    uint8_t *output, size_t output_size)
{
    (void)user;
    if (!input || !output || !input_size || !output_size || input_size > UINT32_MAX || output_size > UINT32_MAX)
        return MIYAKO_MEDIA_INVALID_R72;
    z_stream stream;
    memset(&stream, 0, sizeof(stream));
    stream.next_in = (Bytef *)input; stream.avail_in = (uInt)input_size;
    stream.next_out = output; stream.avail_out = (uInt)output_size;
    if (inflateInit(&stream) != Z_OK) return MIYAKO_MEDIA_DECODE_R72;
    int status = inflate(&stream, Z_FINISH);
    int valid = status == Z_STREAM_END && !stream.avail_in && stream.total_out == output_size;
    int ended = inflateEnd(&stream);
    return valid && ended == Z_OK ? 0 : MIYAKO_MEDIA_DECODE_R72;
}
