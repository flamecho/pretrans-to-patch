#ifndef MIYAKO_VITA_AUDIO_H
#define MIYAKO_VITA_AUDIO_H
#include "miyako_bgm.h"
#include "miyako_sfx.h"
#include "miyako_voice.h"
int miyako_audio_start(const char *path, int loop);
int miyako_audio_voice(const char *archive, const char *key);
void miyako_audio_stop(void);
int miyako_audio_stop_checked(void);
int miyako_audio_status(void);
/* Current inspector music channel; formal multi-channel mixing is pending. */
int miyako_audio_music_level(int level);
const MiyakoBgmBackend *miyako_audio_bgm_backend(void);
const MiyakoSfxBackend *miyako_audio_sfx_backend(void);
int miyako_audio_sfx_stop(void);
const MiyakoVoiceBackend *miyako_audio_voice_backend(void);
int miyako_audio_voice_stop(void);
#endif
