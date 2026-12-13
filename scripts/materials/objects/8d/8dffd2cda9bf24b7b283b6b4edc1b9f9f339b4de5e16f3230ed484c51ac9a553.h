#ifndef MIYAKO_VOICE_H
#define MIYAKO_VOICE_H
#include "miyako_settings.h"

/* Original channel3 only. Extra overlay voices4..9/pan are explicit gaps. */
typedef struct {
    int (*start)(void *user, const char *key, int db);
    int (*stop)(void *user);
    int (*volume)(void *user, int db);
    int (*status)(void *user); /* 1 playing,0 drained,<0 error */
} MiyakoVoiceBackend;
typedef struct {
    MiyakoVm *vm;
    MiyakoVoiceBackend backend;
    void *user;
    int bound, requested, db;
    char key[128];
} MiyakoVoice;
int miyako_voice_init(MiyakoVoice *voice, MiyakoVm *vm,
                       const MiyakoVoiceBackend *backend, void *user);
int miyako_voice_character(const char *key);
int miyako_voice_command(MiyakoVoice *voice, const MiyakoInstruction *row);
int miyako_voice_finished(MiyakoVoice *voice, int32_t *finished);
int miyako_voice_stop(MiyakoVoice *voice);
int miyako_voice_tick(MiyakoVoice *voice);
int miyako_voice_close(MiyakoVoice *voice);
#endif
