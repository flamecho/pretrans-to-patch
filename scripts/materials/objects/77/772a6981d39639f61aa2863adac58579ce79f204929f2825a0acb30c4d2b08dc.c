#include "miyako_sfx.h"
#include <limits.h>
#include <string.h>

int miyako_sfx_init(MiyakoSfx *sfx, MiyakoVm *vm, const MiyakoBootstrap *names,
                    const MiyakoSfxBackend *backend, void *user) {
    if (!sfx || !vm || !names || !names->chapter_names || !names->chapter_count ||
        !backend || !backend->start || !backend->stop || !backend->status) return -93;
    memset(sfx,0,sizeof(*sfx));
    /* Historical chapter_names is the native SE table: stride0x84,
       file key[128], signed per-file gain correction at0x80. */
    sfx->vm=vm; sfx->tracks=names->chapter_names; sfx->count=names->chapter_count;
    sfx->backend=*backend; sfx->user=user; sfx->bound=1; sfx->last_channel=1;
    sfx->last_sound=-1;
    return 0;
}
int miyako_sfx_play(MiyakoSfx *sfx, unsigned index) {
    if (!sfx || !sfx->bound || index>=sfx->count) return -93;
    int32_t enabled, level;
    if (miyako_vm_get(sfx->vm,99,15,&enabled) || miyako_vm_get(sfx->vm,99,8,&level)) return -93;
    /* 0x42d9a0 returns before resource loading when SE is disabled. */
    if (!enabled) { sfx->last_sound=(int)index; return 0; }
    const uint8_t *entry=sfx->tracks+(size_t)index*0x84;
    const uint8_t *end=memchr(entry,0,128);
    char key[128];
    if (!end || miyako_resource_key(key,sizeof(key),entry,(size_t)(end-entry)) ||
        strncmp(key,"se/",3)) return -93;
    uint32_t bits=(uint32_t)entry[128]|((uint32_t)entry[129]<<8)|
                  ((uint32_t)entry[130]<<16)|((uint32_t)entry[131]<<24);
    int64_t adjustment=-(int64_t)(int32_t)bits*100;
    if (adjustment<INT_MIN || adjustment>INT_MAX) return -93;
    int a=sfx->backend.status(sfx->user,1), b=sfx->backend.status(sfx->user,2);
    if (a<0 || b<0) return -94;
    int channel=!a ? 1 : !b ? 2 : sfx->last_channel==1 ? 2 : 1;
    int db=miyako_settings_volume_db(level,0,(int)adjustment);
    if (sfx->backend.start(sfx->user,(unsigned)channel,key,db)) return -94;
    sfx->last_channel=channel; sfx->last_sound=(int)index;
    return 0;
}
int miyako_sfx_tick(MiyakoSfx *sfx) {
    if (!sfx || !sfx->bound) return 0;
    for (unsigned channel=1;channel<=2;++channel)
        if (sfx->backend.status(sfx->user,channel)<0) return -94;
    return 0;
}
int miyako_sfx_finished(MiyakoSfx *sfx,int32_t *finished) {
    if (!sfx || !sfx->bound || !finished) return -93;
    int32_t enabled;
    if (miyako_vm_get(sfx->vm,99,15,&enabled)) return -93;
    if (!enabled) { *finished=1;return 0; }
    int a=sfx->backend.status(sfx->user,1),b=sfx->backend.status(sfx->user,2);
    if (a<0 || b<0) return -94;
    *finished=!a && !b;return 0;
}
int miyako_sfx_stop(MiyakoSfx *sfx) {
    if (!sfx || !sfx->bound) return -93;
    int failed=0;
    for (unsigned channel=1;channel<=2;++channel)
        if (sfx->backend.stop(sfx->user,channel)) failed=1;
    return failed ? -94 : 0;
}
int miyako_sfx_close(MiyakoSfx *sfx) {
    if (!sfx || !sfx->bound) return 0;
    int failed=0;
    for (unsigned channel=1;channel<=2;++channel)
        if (sfx->backend.stop(sfx->user,channel)) failed=1;
    if (failed) return -94;
    memset(sfx,0,sizeof(*sfx)); return 0;
}
