#ifndef MIYAKO_SFX_H
#define MIYAKO_SFX_H
#include "miyako_bootstrap.h"
#include "miyako_settings.h"

/* Original automatic one-shot SE channels1/2. Script looping/forced-channel
   commands and voice are not implemented by this limited UI interface. */
typedef struct {
    int (*start)(void *user, unsigned channel, const char *key, int db);
    int (*stop)(void *user, unsigned channel);
    int (*status)(void *user, unsigned channel); /*0=idle,1=playing,<0=fault*/
} MiyakoSfxBackend;
typedef struct {
    MiyakoVm *vm;
    const uint8_t *tracks;
    uint32_t count;
    MiyakoSfxBackend backend;
    void *user;
    int bound, last_channel, last_sound;
} MiyakoSfx;
int miyako_sfx_init(MiyakoSfx *sfx, MiyakoVm *vm, const MiyakoBootstrap *names,
                    const MiyakoSfxBackend *backend, void *user);
int miyako_sfx_play(MiyakoSfx *sfx, unsigned index);
/* Channel1 exclusion for native script looping SE is not exposed: those
   commands remain unsupported. Both supported one-shot channels are polled. */
int miyako_sfx_finished(MiyakoSfx *sfx, int32_t *finished);
int miyako_sfx_stop(MiyakoSfx *sfx);
int miyako_sfx_tick(MiyakoSfx *sfx);
int miyako_sfx_close(MiyakoSfx *sfx);
#endif
