#ifndef MIYAKO_PCM_STREAM_H
#define MIYAKO_PCM_STREAM_H
#include "miyako_formats.h"
#include <stdio.h>
typedef struct {
    MiyakoPcm pcm;
    FILE *file;
    uint32_t position;
    int loop;
} MiyakoPcmStream;
int miyako_pcm_stream_open(MiyakoPcmStream *stream, const char *path, int loop);
void miyako_pcm_stream_close(MiyakoPcmStream *stream);
/* Fill across loop boundaries. Only a final nonlooping block is zero-padded.
   1=data available, 0=finished, negative=error; frames reports real PCM frames. */
int miyako_pcm_stream_read(MiyakoPcmStream *stream, int16_t *out, size_t capacity_frames,
                           size_t *frames);
#endif
