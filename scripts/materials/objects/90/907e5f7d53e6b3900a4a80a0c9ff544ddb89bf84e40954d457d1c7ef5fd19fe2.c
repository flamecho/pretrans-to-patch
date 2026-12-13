#include "miyako_resources.h"
#include "miyako_xpcm.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <zlib.h>

int miyako_read_file(const char *path, uint8_t **bytes, size_t *size, size_t limit) {
    if (!path || !bytes || !size) return -1;
    *bytes = NULL; *size = 0;
    FILE *file = fopen(path, "rb");
    if (!file) return -2;
    if (fseek(file, 0, SEEK_END)) { fclose(file); return -3; }
    long length = ftell(file);
    if (length <= 0 || (unsigned long)length > limit || fseek(file, 0, SEEK_SET)) { fclose(file); return -4; }
    uint8_t *buffer = malloc((size_t)length);
    if (!buffer) { fclose(file); return -5; }
    if (fread(buffer, 1, (size_t)length, file) != (size_t)length || ferror(file)) {
        free(buffer); fclose(file); return -6;
    }
    fclose(file);
    *bytes = buffer; *size = (size_t)length;
    return 0;
}

void miyako_free_surface(MiyakoSurface *surface) {
    if (surface) { free(surface->pixels); memset(surface, 0, sizeof(*surface)); }
}

int miyako_load_crx(const char *path, MiyakoSurface *surface, MiyakoCrx *metadata) {
    uint8_t *file = NULL;
    size_t size;
    int status = miyako_read_file(path, &file, &size, MIYAKO_MAX_FILE);
    if (status) return status - 10;
    status = miyako_load_crx_bytes(file, size, surface, metadata);
    free(file);
    return status;
}

int miyako_load_crx_bytes(const uint8_t *file, size_t size, MiyakoSurface *surface, MiyakoCrx *metadata) {
    if (!surface || !metadata) return -1;
    memset(surface, 0, sizeof(*surface));
    uint8_t *inflated = NULL, *pixels = NULL;
    int status = miyako_crx_header(metadata, file, size);
    if (status) { status -= 20; goto finish; }
    size_t count = (size_t)metadata->width * metadata->height;
    if (count > MIYAKO_MAX_IMAGE_PIXELS) { status = -30; goto finish; }
    /* Channel RLE can exceed raw data: at most 3 encoded bytes per sample. */
    size_t bound = count * metadata->pixel_size * 3 + metadata->height;
    inflated = malloc(bound);
    pixels = malloc(count * 4);
    if (!inflated || !pixels) { status = -31; goto finish; }
    z_stream stream;
    memset(&stream, 0, sizeof(stream));
    stream.next_in = (Bytef *)file + metadata->payload_offset;
    stream.avail_in = (uInt)(size - metadata->payload_offset);
    stream.next_out = inflated;
    stream.avail_out = (uInt)bound;
    int zstatus = inflateInit(&stream);
    if (zstatus != Z_OK) { status = -32; goto finish; }
    zstatus = inflate(&stream, Z_FINISH);
    size_t inflated_size = stream.total_out;
    int stream_ok = zstatus == Z_STREAM_END && stream.avail_in == 0;
    inflateEnd(&stream);
    if (!stream_ok) { status = -33; goto finish; }
    status = miyako_crx_pixels(metadata, file, size, inflated, inflated_size, pixels, count * 4);
    if (status) { status -= 40; goto finish; }
    surface->pixels = pixels;
    surface->width = metadata->width; surface->height = metadata->height;
    surface->stride = metadata->width * 4;
    pixels = NULL;
finish:
    free(pixels); free(inflated);
    return status;
}

int miyako_load_font(const char *root, int number, uint8_t **data, size_t *size) {
    if (number < 0 || number > 5) return -1;
    char path[512];
    int n = snprintf(path, sizeof(path), "%s/AdvData/GRP/font%d.img", root, number);
    if (n < 0 || (size_t)n >= sizeof(path)) return -2;
    int result = miyako_read_file(path, data, size, 2986568);
    if (!result && *size != 2986568) { free(*data); *data = NULL; *size = 0; return -3; }
    return result;
}

int miyako_load_palette(const char *root, unsigned table, unsigned index, uint8_t rgba[16][4]) {
    (void)root;
    if (!rgba || table != 0 || index != 7) return -1;
    static const uint8_t palette[16][4] = {
        {0,0,0,0}, {0,0,0,63}, {0,0,0,111}, {0,0,0,159},
        {0,0,0,207}, {0,0,0,191}, {0,0,0,223}, {0,0,0,239},
        {0,0,0,255}, {159,159,159,95}, {175,175,175,127}, {191,191,191,159},
        {207,207,207,175}, {223,223,223,191}, {239,239,239,223}, {255,255,255,255}
    };
    memcpy(rgba, palette, sizeof(palette));
    return 0;
}

int miyako_load_voice(const char *archive, const char *key, MiyakoPcm *metadata, uint8_t **pcm) {
    if (!archive || !key || !metadata || !pcm) return -1;
    *pcm=NULL;
    FILE *file=fopen(archive,"rb");
    if (!file) return -2;
    int result=-3;
    uint8_t *index=NULL,*packed=NULL,*encoded=NULL,*output=NULL;
    if (fseek(file,0,SEEK_END)) goto done;
    long archive_length=ftell(file);
    if (archive_length<4 || fseek(file,0,SEEK_SET)) goto done;
    uint8_t first[4];
    if (fread(first,1,4,file)!=4) goto done;
    uint32_t count=(uint32_t)first[0]|((uint32_t)first[1]<<8)|((uint32_t)first[2]<<16)|((uint32_t)first[3]<<24);
    if (!count || count>1000000) goto done;
    size_t index_size=4+(size_t)count*64;
    if (index_size>(size_t)archive_length) goto done;
    index=malloc(index_size);
    if (!index) { result=-4; goto done; }
    memcpy(index,first,4);
    if (fread(index+4,1,index_size-4,file)!=index_size-4) goto done;
    size_t offset,length;
    if (miyako_voice_find(index,index_size,(size_t)archive_length,key,&offset,&length)) { result=-5; goto done; }
    uint8_t header[32];
    if (fseek(file,(long)offset,SEEK_SET) || fread(header,1,32,file)!=32) goto done;
    uint32_t packed_size;
    unsigned extra;
    if (miyako_xpcm3_header(metadata,header,32,length,&packed_size,&extra)) { result=-6; goto done; }
    size_t encoded_size=((metadata->data_bytes/2+4063)/4064)*8192;
    packed=malloc(packed_size); encoded=malloc(encoded_size); output=malloc(metadata->data_bytes);
    if (!packed || !encoded || !output) { result=-7; goto done; }
    if (fread(packed,1,packed_size,file)!=packed_size) goto done;
    z_stream stream;
    memset(&stream,0,sizeof(stream));
    stream.next_in=packed; stream.avail_in=packed_size;
    stream.next_out=encoded; stream.avail_out=(uInt)encoded_size;
    if (inflateInit(&stream)!=Z_OK) { result=-8; goto done; }
    int status=inflate(&stream,Z_FINISH);
    int valid=status==Z_STREAM_END && !stream.avail_in && stream.total_out==encoded_size;
    inflateEnd(&stream);
    if (!valid) { result=-9; goto done; }
    result=miyako_xpcm_transform(encoded,encoded_size,output,metadata->data_bytes,extra);
    if (!result) { *pcm=output; output=NULL; }
done:
    free(index); free(packed); free(encoded); free(output); fclose(file);
    return result;
}
