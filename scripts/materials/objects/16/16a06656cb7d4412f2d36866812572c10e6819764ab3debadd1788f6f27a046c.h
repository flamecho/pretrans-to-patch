#ifndef MIYAKO_BGM_H
#define MIYAKO_BGM_H
#include "miyako_bootstrap.h"
#include "miyako_settings.h"

/* Backend start acknowledges a validated stream and an opened output port.
   volume acknowledges a queued value; asynchronous failures surface in status.
   status: 1=playing, 0=finished/stopped, negative=failure. */
typedef struct {
    int (*start)(void *user, const char *key, int loop, int db);
    int (*stop)(void *user);
    int (*volume)(void *user, int db);
    int (*status)(void *user);
} MiyakoBgmBackend;
typedef struct {
    MiyakoVm *vm;
    const uint8_t *tracks;
    unsigned count;
    MiyakoBgmBackend backend;
    void *user;
    int bound, loaded, fault;
    int requested_track, requested_attenuation, requested_once;
    int actual_track, attenuation, adjustment, level;
    int fading, replacing, fade_db, fade_speed;
    int pending_track, pending_once, pending_attenuation;
    uint64_t now_ms, next_ms;
    int clock_ready;
} MiyakoBgm;

int miyako_bgm_init(MiyakoBgm *bgm, MiyakoVm *vm, const MiyakoBootstrap *names,
                    const MiyakoBgmBackend *backend, void *user);
int miyako_bgm_close(MiyakoBgm *bgm);
int miyako_bgm_stop(MiyakoBgm *bgm);
/* Native0x42d960: disabled is finished; a pending replacement is busy. */
int miyako_bgm_finished(MiyakoBgm *bgm, int32_t *finished);
int miyako_bgm_level(MiyakoBgm *bgm, int32_t level);
int miyako_bgm_command(MiyakoBgm *bgm, const MiyakoInstruction *row);
int miyako_bgm_tick(MiyakoBgm *bgm, uint64_t now_ms);
int miyako_bgm_track(const MiyakoBgm *bgm, unsigned index, char key[128], int *adjustment);
#endif
