#include "miyako_pcm_stream.h"
#include <string.h>
int miyako_pcm_stream_open(MiyakoPcmStream *stream, const char *path, int loop) {
    if (!stream || !path || (loop!=0 && loop!=1)) return -1;
    MiyakoPcmStream candidate;
    memset(&candidate,0,sizeof(candidate)); candidate.loop=loop;
    candidate.file=fopen(path,"rb");
    if (!candidate.file) return -2;
    uint8_t header[28];
    int result=-3;
    if (!fseek(candidate.file,0,SEEK_END)) {
        long size=ftell(candidate.file);
        if (size>=28 && !fseek(candidate.file,0,SEEK_SET) &&
            fread(header,1,28,candidate.file)==28 &&
            !miyako_pcm_header(&candidate.pcm,header,28,(size_t)size) && candidate.pcm.data_bytes) result=0;
    }
    if (result) { fclose(candidate.file); return result; }
    *stream=candidate; return 0;
}
void miyako_pcm_stream_close(MiyakoPcmStream *stream) {
    if (!stream) return;
    if (stream->file) fclose(stream->file);
    memset(stream,0,sizeof(*stream));
}
int miyako_pcm_stream_read(MiyakoPcmStream *stream, int16_t *out, size_t capacity_frames,
                           size_t *frames) {
    if (!stream || !stream->file || !out || !frames || !capacity_frames ||
        capacity_frames>65536 || !stream->pcm.data_bytes || !stream->pcm.block_align ||
        stream->position>stream->pcm.data_bytes) return -1;
    *frames=0;
    size_t bytes=capacity_frames*stream->pcm.block_align, done=0;
    memset(out,0,bytes);
    while (done<bytes) {
        if (stream->position==stream->pcm.data_bytes) {
            if (!stream->loop) break;
            if (fseek(stream->file,28,SEEK_SET)) return -2;
            stream->position=0;
        }
        size_t wanted=stream->pcm.data_bytes-stream->position;
        if (wanted>bytes-done) wanted=bytes-done;
        if (fread((uint8_t *)out+done,1,wanted,stream->file)!=wanted) return -3;
        stream->position+=(uint32_t)wanted; done+=wanted;
    }
    *frames=done/stream->pcm.block_align;
    return done ? 1 : 0;
}
