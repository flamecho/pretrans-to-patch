#include "miyako_voice.h"
#include "miyako_bootstrap.h"
#include <string.h>

int miyako_voice_init(MiyakoVoice *v, MiyakoVm *vm,
                       const MiyakoVoiceBackend *backend, void *user) {
    if (!v || !vm || !backend || !backend->start || !backend->stop ||
        !backend->status || !backend->volume || v->bound) return -129;
    memset(v,0,sizeof(*v));v->vm=vm;v->backend=*backend;v->user=user;v->bound=1;
    return 0;
}
int miyako_voice_character(const char *key) {
    /*0x4690c0, comparison uses only TWO bytes, not the whole suffix.
      GEN=3,ITI=4 differs from the title's selection order.*/
    static const char *names[]={"se","iz","ra","ge","it","ni","do","to","ho","na","yo"};
    if (!key) return -1;
    const char *last=strrchr(key,'_');
    for (const char *p=key;*p;++p)
        if ((p==key || p[-1]=='/') && !strncmp(p,"system",6)) return 11;
    if (last) for (int i=0;i<11;++i) if (!strncmp(last+1,names[i],2)) return i;
    return 11;
}
int miyako_voice_finished(MiyakoVoice *v,int32_t *finished) {
    if (!v || !v->bound || !finished) return -129;
    int32_t enabled;
    if (miyako_vm_get(v->vm,99,5,&enabled)) return -129;
    /*0x42df50: disabled or idle is ONE, not zero.*/
    if (!enabled) { *finished=1;return 0; }
    int status=v->backend.status(v->user);
    if (status<0) return -130;
    *finished=!status;return 0;
}
int miyako_voice_stop(MiyakoVoice *v) {
    if (!v || !v->bound) return -129;
    if (v->backend.stop(v->user)) return -130;
    /* Original also releases overlay channels4..9. They cannot be requested
       by this port yet, so no untracked overlay can survive this stop. */
    v->requested=0;v->key[0]=0;return 0;
}
int miyako_voice_command(MiyakoVoice *v,const MiyakoInstruction *row) {
    if (!v || !v->bound || !row || row->op!=0x37 || !row->text ||
        !row->text_size || row->text_size>=128 || memchr(row->text,0,row->text_size)) return -129;
    if ((row->text_size==1 && row->text[0]=='-') ||
        (row->text_size==2 && !memcmp(row->text,"--",2))) {
        return miyako_voice_stop(v);
    }
    /*Pan and pending-layout transitions are handled separately, not omitted.*/
    if (row->text[0]=='<' || row->text[0]=='>') return -129;
    const uint8_t *text=row->text;size_t size=row->text_size;
    if (text[0]=='=') { ++text;--size; }
    char key[128];
    if (!size || miyako_resource_key(key,sizeof(key),text,size) || strncmp(key,"voice/",6)) return -129;
    int32_t enabled,level,muted;
    if (miyako_vm_get(v->vm,99,5,&enabled) || miyako_vm_get(v->vm,99,9,&level)) return -129;
    if (!enabled) return 0;
    int system=0;
    for (const char *p=key;*p;++p)
        if ((p==key || p[-1]=='/') && !strncmp(p,"system",6)) system=1;
    if (!system) {
        int character=miyako_voice_character(key);
        if (miyako_vm_get(v->vm,100,60+character,&muted)) return -129;
        /*Muted/disabled requests leave an already playing voice alone.*/
        if (muted) return 0;
    }
    int db=miyako_settings_volume_db(level,0,0);
    if (v->backend.start(v->user,key,db)) return -130;
    strcpy(v->key,key);v->db=db;v->requested=1;return 0;
}
int miyako_voice_tick(MiyakoVoice *v) {
    if (!v || !v->bound) return 0;
    int status=v->backend.status(v->user);
    if (status<0) return -130;
    if (status) {
        int32_t level;
        if (miyako_vm_get(v->vm,99,9,&level)) return -129;
        int db=miyako_settings_volume_db(level,0,0);
        if (db!=v->db) {
            if (v->backend.volume(v->user,db)) return -130;
            v->db=db;
        }
    }
    return 0;
}
int miyako_voice_close(MiyakoVoice *v) {
    if (!v || !v->bound) return 0;
    if (v->backend.stop(v->user)) return -130;
    memset(v,0,sizeof(*v));return 0;
}
