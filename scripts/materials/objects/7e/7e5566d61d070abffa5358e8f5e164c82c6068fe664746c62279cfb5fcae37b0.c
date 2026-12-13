#include "miyako_bgm.h"
#include <limits.h>
#include <string.h>

static int gain(const MiyakoBgm *bgm) {
    return miyako_settings_volume_db(bgm->level, bgm->attenuation, bgm->adjustment);
}
int miyako_bgm_track(const MiyakoBgm *bgm, unsigned index, char key[128], int *adjustment) {
    if (!bgm || !bgm->bound || index >= bgm->count || !key || !adjustment) return -90;
    /* The historical bootstrap field voice_names is actually the BGM table.
       Native 0x42d670 uses 0xc0 stride and signed correction at offset0xbc. */
    const uint8_t *entry = bgm->tracks + (size_t)index * 0xc0;
    const uint8_t *end = memchr(entry, 0, 128);
    if (!end || miyako_resource_key(key,128,entry,(size_t)(end-entry))) return -90;
    uint32_t bits = (uint32_t)entry[188] | ((uint32_t)entry[189]<<8) |
                    ((uint32_t)entry[190]<<16) | ((uint32_t)entry[191]<<24);
    int64_t correction = -(int64_t)(int32_t)bits * 100;
    if (correction < INT_MIN || correction > INT_MAX) return -90;
    *adjustment = (int)correction;
    return 0;
}
int miyako_bgm_init(MiyakoBgm *bgm, MiyakoVm *vm, const MiyakoBootstrap *names,
                    const MiyakoBgmBackend *backend, void *user) {
    if (!bgm || !vm || !names || !names->voice_names || !names->voice_count ||
        !backend || !backend->start || !backend->stop || !backend->volume || !backend->status) return -90;
    MiyakoBgm candidate;
    memset(&candidate,0,sizeof(candidate));
    candidate.vm=vm; candidate.tracks=names->voice_names; candidate.count=names->voice_count;
    candidate.backend=*backend; candidate.user=user; candidate.bound=1; candidate.level=25;
    candidate.requested_track=candidate.actual_track=candidate.pending_track=-1;
    for (unsigned i=0;i<candidate.count;++i) {
        char key[128]; int adjustment;
        if (miyako_bgm_track(&candidate,i,key,&adjustment)) return -90;
    }
    *bgm=candidate;
    return 0;
}
int miyako_bgm_close(MiyakoBgm *bgm) {
    if (!bgm || !bgm->bound) return 0;
    if (bgm->backend.stop(bgm->user)) return -91;
    memset(bgm,0,sizeof(*bgm));
    return 0;
}
int miyako_bgm_level(MiyakoBgm *bgm, int32_t level) {
    if (!bgm || !bgm->bound || bgm->fault) return -91;
    int previous=bgm->level;
    bgm->level=level;
    if (bgm->loaded && bgm->backend.volume(bgm->user,gain(bgm))) {
        bgm->level=previous; return -91;
    }
    return 0;
}
static int start(MiyakoBgm *bgm, int track, int once, int attenuation) {
    char key[128]; int adjustment;
    if (miyako_bgm_track(bgm,(unsigned)track,key,&adjustment)) return -90;
    int db=miyako_settings_volume_db(bgm->level,attenuation,adjustment);
    if (bgm->backend.start(bgm->user,key,!once,db)) return -91;
    bgm->actual_track=track; bgm->attenuation=attenuation; bgm->adjustment=adjustment;
    bgm->loaded=1;
    return 0;
}
static int begin_fade(MiyakoBgm *bgm) {
    if (!bgm->clock_ready || bgm->now_ms>UINT64_MAX-10) return -92;
    if (!bgm->fading) {
        bgm->fade_db=gain(bgm); bgm->next_ms=bgm->now_ms+10;
    }
    bgm->fading=1;
    return 0;
}
int miyako_bgm_stop(MiyakoBgm *bgm) {
    if (!bgm || !bgm->bound || bgm->fault) return -91;
    if (bgm->backend.stop(bgm->user)) return -91;
    bgm->loaded=bgm->fading=bgm->replacing=0;
    bgm->requested_track=bgm->actual_track=bgm->pending_track=-1;
    return 0;
}
int miyako_bgm_finished(MiyakoBgm *bgm,int32_t *finished) {
    if (!bgm || !bgm->bound || bgm->fault || !finished) return -91;
    int32_t enabled;
    if (miyako_vm_get(bgm->vm,99,14,&enabled)) return -93;
    if (!enabled) { *finished=1;return 0; }
    if (bgm->replacing) { *finished=0;return 0; }
    int status=bgm->backend.status(bgm->user);
    if (status<0) return -91;
    if (!status) bgm->requested_track=-1;
    *finished=!status;return 0;
}
int miyako_bgm_command(MiyakoBgm *bgm, const MiyakoInstruction *row) {
    if (!bgm || !bgm->bound || !row || bgm->fault) return -91;
    if (row->op==0x11) {
        if (row->arg>3 || (row->values[0]>>8)) return -90;
        if (bgm->loaded && begin_fade(bgm)) return -92;
        bgm->fade_speed=row->arg; bgm->pending_track=-1; bgm->requested_track=-1;
        return 0;
    }
    if (row->op!=5) return -90;
    unsigned track=row->arg, mode=row->values[0]>>8;
    int attenuation=0;
    size_t after=bgm->vm->position;
    MiyakoInstruction extra;
    int next=miyako_mes_instruction(&bgm->vm->mes,after,&extra);
    if (next<0) return -90;
    if (next && extra.op==6) {
        /* Native consumes the full record and uses only its first operand. */
        attenuation=extra.arg; after+=extra.size;
    }
    if (track==255) {
        if (miyako_bgm_stop(bgm)) return -91;
        bgm->vm->position=after; return 0;
    }
    /* 254 comes from the music-gallery selection, whose UI is not connected.
       Never substitute a previous track or a fabricated gallery selection. */
    if (track==254 || track>=bgm->count || mode>2) return -90;
    int32_t enabled;
    if (miyako_vm_get(bgm->vm,99,14,&enabled)) return -93;
    if (mode==1 && bgm->requested_track==(int)track) {
        if (bgm->requested_attenuation!=attenuation) {
            int db=miyako_settings_volume_db(bgm->level,attenuation,bgm->adjustment);
            if (bgm->loaded && bgm->backend.volume(bgm->user,db)) return -91;
            bgm->attenuation=attenuation; bgm->requested_attenuation=attenuation;
        }
    } else {
        if (!enabled) bgm->attenuation=attenuation;
        else {
            if (bgm->loaded) {
                if (begin_fade(bgm)) return -92;
                bgm->pending_track=(int)track; bgm->pending_once=mode==2;
                bgm->pending_attenuation=attenuation; bgm->replacing=1;
            } else if (start(bgm,(int)track,mode==2,attenuation)) return -91;
            /* Bank95 is the original music-unlocked byte array. It is saved
               by the existing settings writer, not a separate PC save edit. */
            if (miyako_vm_set(bgm->vm,95,(int)track,1)) return -93;
        }
        bgm->requested_track=(int)track; bgm->requested_once=mode==2;
        bgm->requested_attenuation=attenuation;
    }
    bgm->vm->position=after;
    return 0;
}
int miyako_bgm_tick(MiyakoBgm *bgm, uint64_t now_ms) {
    if (!bgm || !bgm->bound || bgm->fault) return -91;
    if (bgm->clock_ready && now_ms<bgm->now_ms) return -92;
    bgm->now_ms=now_ms; bgm->clock_ready=1;
    if (bgm->loaded && bgm->backend.status(bgm->user)<0) { bgm->fault=1; return -91; }
    static const int steps[4]={150,110,80,40};
    /* Max126 events for the slowest native fade; no loop proportional to a
       clock jump. Like the native timer, replacement starts after old release. */
    for (unsigned i=0;bgm->fading && now_ms>=bgm->next_ms && i<126;++i) {
        if (bgm->fade_db>-5000) {
            if (bgm->next_ms>UINT64_MAX-10) return -92;
            int db=bgm->fade_db-(bgm->replacing ? 800 : steps[bgm->fade_speed]);
            if (bgm->backend.volume(bgm->user,db)) { bgm->fault=1; return -91; }
            bgm->fade_db=db; bgm->next_ms+=10;
        } else {
            if (bgm->backend.stop(bgm->user)) { bgm->fault=1; return -91; }
            bgm->loaded=bgm->fading=bgm->replacing=0; bgm->actual_track=-1;
            int track=bgm->pending_track;
            if (track>=0 && start(bgm,track,bgm->pending_once,bgm->pending_attenuation)) {
                bgm->fault=1; return -91;
            }
            bgm->pending_track=-1;
        }
    }
    return 0;
}
