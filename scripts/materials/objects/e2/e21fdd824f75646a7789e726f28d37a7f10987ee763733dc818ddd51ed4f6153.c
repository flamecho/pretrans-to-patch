#include "vita_audio.h"
#include "miyako_resources.h"
#include "miyako_pcm_stream.h"
#include "miyako_resample.h"
#include <psp2/audioout.h>
#include <psp2/kernel/threadmgr.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

/* BGM/inspector share channel0. Two independent one-shot SE channels use MAIN
   ports at48000Hz. This is not the complete original voice/SE mixer. Main
   thread exclusively starts/joins; workers own their file/output allocations. */
typedef struct {
    SceUID thread;
    int stop_request, status, direct_db, native_mode, port, voice_mode, initial_db;
    MiyakoPcmStream stream;
    MiyakoPcm pcm;
    uint8_t *decoded;
} AudioChannel;
static AudioChannel channels[4]={{.thread=-1,.port=-1},{.thread=-1,.port=-1},{.thread=-1,.port=-1},{.thread=-1,.port=-1}};
static int music_level=25;

int miyako_audio_music_level(int level) {
    __atomic_store_n(&music_level,level,__ATOMIC_RELEASE); return 0;
}
static int desired_db(AudioChannel *ch) {
    if (ch->native_mode) return __atomic_load_n(&ch->direct_db,__ATOMIC_ACQUIRE);
    if (ch->voice_mode) return -602;
    return miyako_settings_volume_db(__atomic_load_n(&music_level,__ATOMIC_ACQUIRE),0,0);
}
static int volume(AudioChannel *ch,int db) {
    int gain=db<=-10000 ? 0 : (int)(pow(10.0,db/2000.0)*SCE_AUDIO_VOLUME_0DB+0.5);
    if (ch->voice_mode && !ch->native_mode) gain=SCE_AUDIO_VOLUME_0DB/2;
    int levels[2]={gain,gain};
    return sceAudioOutSetVolume(ch->port,SCE_AUDIO_VOLUME_FLAG_L_CH|SCE_AUDIO_VOLUME_FLAG_R_CH,levels);
}
static int release_output(AudioChannel *ch) {
    int result=0;
    if (ch->port>=0) {
        if (sceAudioOutOutput(ch->port,NULL)<0) result=-8;
        if (sceAudioOutReleasePort(ch->port)<0) result=-9;
        ch->port=-1;
    }
    miyako_pcm_stream_close(&ch->stream);
    free(ch->decoded); ch->decoded=NULL;
    return result;
}
static int run_worker(AudioChannel *ch) {
    int result=0, applied=ch->initial_db;
    uint32_t position=0;
    int16_t samples[2048];
    while (!__atomic_load_n(&ch->stop_request,__ATOMIC_ACQUIRE)) {
        int db=desired_db(ch);
        if (db!=applied) {
            if (volume(ch,db)<0) { result=-6; break; }
            applied=db;
        }
        size_t frames=0;
        if (ch->decoded) {
            size_t bytes=1024*ch->pcm.block_align, wanted=ch->pcm.data_bytes-position;
            if (!wanted) break;
            if (wanted>bytes) wanted=bytes;
            memset(samples,0,bytes); memcpy(samples,ch->decoded+position,wanted);
            position+=(uint32_t)wanted; frames=wanted/ch->pcm.block_align;
        } else {
            int got=miyako_pcm_stream_read(&ch->stream,samples,1024,&frames);
            if (got<0) { result=-7; break; }
            if (!got) break;
        }
        if (!frames) break;
        if (sceAudioOutOutput(ch->port,samples)<0) { result=-8; break; }
    }
    int released=release_output(ch);
    if (!result) result=released;
    __atomic_store_n(&ch->status,result,__ATOMIC_RELEASE);
    return sceKernelExitThread(0);
}
static int worker0(SceSize args,void *argp) { (void)args;(void)argp;return run_worker(&channels[0]); }
static int worker1(SceSize args,void *argp) { (void)args;(void)argp;return run_worker(&channels[1]); }
static int worker2(SceSize args,void *argp) { (void)args;(void)argp;return run_worker(&channels[2]); }
static int worker3(SceSize args,void *argp) { (void)args;(void)argp;return run_worker(&channels[3]); }
static int stop(AudioChannel *ch) {
    if (ch->thread<0) return 0;
    __atomic_store_n(&ch->stop_request,1,__ATOMIC_RELEASE);
    if (sceKernelWaitThreadEnd(ch->thread,NULL,NULL)<0) return -10;
    if (sceKernelDeleteThread(ch->thread)<0) return -11;
    ch->thread=-1;
    return __atomic_load_n(&ch->status,__ATOMIC_ACQUIRE)<0 ? -12 : 0;
}
int miyako_audio_stop_checked(void) { return stop(&channels[0]); }
void miyako_audio_stop(void) { (void)miyako_audio_stop_checked(); }
int miyako_audio_sfx_stop(void) {
    int a=stop(&channels[1]), b=stop(&channels[2]); return a ? a : b;
}
int miyako_audio_voice_stop(void) { return stop(&channels[3]); }
static int resample(MiyakoPcmStream *stream,MiyakoPcm *pcm,uint8_t **decoded) {
    if (pcm->data_bytes>16*1024*1024u) return -2;
    size_t frames=pcm->data_bytes/pcm->block_align;
    size_t count=(size_t)(((uint64_t)frames*48000+pcm->sample_rate-1)/pcm->sample_rate);
    if (count>32*1024*1024u/pcm->block_align) return -2;
    int16_t *input=malloc(pcm->data_bytes), *output=malloc(count*pcm->block_align);
    if (!input || !output) { free(input);free(output);return -2; }
    size_t offset=0;
    while (offset<frames) {
        size_t wanted=frames-offset, read=0;
        if (wanted>65536) wanted=65536;
        if (miyako_pcm_stream_read(stream,input+offset*pcm->channels,wanted,&read)!=1 || read!=wanted) {
            free(input);free(output);return -2;
        }
        offset+=read;
    }
    size_t written=0;
    int result=miyako_resample_48000(input,frames,pcm->channels,pcm->sample_rate,output,count,&written);
    free(input);
    if (result || written!=count) { free(output);return -2; }
    miyako_pcm_stream_close(stream);
    pcm->sample_rate=48000; pcm->byte_rate=48000*pcm->block_align;
    pcm->data_bytes=(uint32_t)(count*pcm->block_align); *decoded=(uint8_t *)output;
    return 0;
}
static int begin(unsigned index,const char *path,const char *key,int loop,int native,int db) {
    if (index>3 || !path || (loop!=0 && loop!=1) || db>0 || db< -10000 ||
        ((index==1 || index==2) && (key || loop)) || (index==3 && (!key || loop))) return -1;
    MiyakoPcmStream candidate;
    memset(&candidate,0,sizeof(candidate));
    MiyakoPcm candidate_pcm;
    uint8_t *candidate_decoded=NULL;
    int result;
    if (key) {
        result=miyako_load_voice(path,key,&candidate_pcm,&candidate_decoded);
        /*MAIN ports require48kHz. Preserve original decoded allocation until
          a validated, bounded resampling output is ready.*/
        if (!result && index==3) {
            size_t frames=candidate_pcm.block_align ? candidate_pcm.data_bytes/candidate_pcm.block_align : 0;
            if (!candidate_decoded || !frames || candidate_pcm.channels<1 || candidate_pcm.channels>2 ||
                candidate_pcm.block_align!=candidate_pcm.channels*2 || !candidate_pcm.sample_rate ||
                candidate_pcm.sample_rate>48000 || candidate_pcm.data_bytes>16*1024*1024u ||
                candidate_pcm.data_bytes%candidate_pcm.block_align) result=-2;
            else {
                size_t count=(size_t)(((uint64_t)frames*48000+candidate_pcm.sample_rate-1)/candidate_pcm.sample_rate);
                if (count>32*1024*1024u/candidate_pcm.block_align) result=-2;
                else {
                    int16_t *output=malloc(count*candidate_pcm.block_align);size_t written=0;
                    if (!output || miyako_resample_48000((int16_t *)candidate_decoded,frames,
                        candidate_pcm.channels,candidate_pcm.sample_rate,output,count,&written) || written!=count) {
                        free(output);result=-2;
                    } else {
                        free(candidate_decoded);candidate_decoded=(uint8_t *)output;
                        candidate_pcm.sample_rate=48000;candidate_pcm.byte_rate=48000*candidate_pcm.block_align;
                        candidate_pcm.data_bytes=(uint32_t)(count*candidate_pcm.block_align);
                    }
                }
            }
        }
    }
    else {
        result=miyako_pcm_stream_open(&candidate,path,loop);
        candidate_pcm=candidate.pcm;
        if (!result && index) result=resample(&candidate,&candidate_pcm,&candidate_decoded);
    }
    if (result) { miyako_pcm_stream_close(&candidate);free(candidate_decoded);return -2; }
    AudioChannel *ch=&channels[index];
    result=stop(ch);
    if (result) { miyako_pcm_stream_close(&candidate);free(candidate_decoded);return result; }
    ch->stream=candidate; ch->pcm=candidate_pcm; ch->decoded=candidate_decoded;
    ch->native_mode=native; ch->voice_mode=key!=NULL;
    __atomic_store_n(&ch->direct_db,db,__ATOMIC_RELEASE);
    ch->port=sceAudioOutOpenPort(index ? SCE_AUDIO_OUT_PORT_TYPE_MAIN : SCE_AUDIO_OUT_PORT_TYPE_BGM,
        1024,ch->pcm.sample_rate,ch->pcm.channels==1 ? SCE_AUDIO_OUT_MODE_MONO : SCE_AUDIO_OUT_MODE_STEREO);
    if (ch->port<0) { release_output(ch);return -5; }
    ch->initial_db=desired_db(ch);
    if (volume(ch,ch->initial_db)<0) { release_output(ch);return -6; }
    __atomic_store_n(&ch->stop_request,0,__ATOMIC_RELEASE);
    __atomic_store_n(&ch->status,1,__ATOMIC_RELEASE);
    int (*workers[4])(SceSize,void *)={worker0,worker1,worker2,worker3};
    const char *names[4]={"miyako_pcm","miyako_se1","miyako_se2","miyako_voice"};
    ch->thread=sceKernelCreateThread(names[index],workers[index],0x10000100,0x10000,0,0,NULL);
    if (ch->thread<0) { release_output(ch);__atomic_store_n(&ch->status,-10,__ATOMIC_RELEASE);return -10; }
    if (sceKernelStartThread(ch->thread,0,NULL)<0) {
        sceKernelDeleteThread(ch->thread);ch->thread=-1;release_output(ch);
        __atomic_store_n(&ch->status,-11,__ATOMIC_RELEASE);return -11;
    }
    return 0;
}
int miyako_audio_start(const char *path,int loop) { return begin(0,path,NULL,loop,0,0); }
int miyako_audio_voice(const char *archive,const char *key) { return key ? begin(0,archive,key,0,0,0) : -1; }
int miyako_audio_status(void) { return __atomic_load_n(&channels[0].status,__ATOMIC_ACQUIRE); }
static int bgm_start(void *user,const char *key,int loop,int db) {
    if (!user || !key || strncmp(key,"music/",6)) return -1;
    char path[512];int n=snprintf(path,sizeof(path),"%s/AdvData/MUSIC/%s.pcm",(const char *)user,key+6);
    if (n<0 || (size_t)n>=sizeof(path)) return -1;
    return begin(0,path,NULL,loop,1,db);
}
static int bgm_stop(void *user) { (void)user;return miyako_audio_stop_checked(); }
static int bgm_volume(void *user,int db) {
    (void)user;
    if (!channels[0].native_mode || db>0 || db< -10000 || miyako_audio_status()<0) return -1;
    __atomic_store_n(&channels[0].direct_db,db,__ATOMIC_RELEASE);return 0;
}
static int bgm_status(void *user) { (void)user;return miyako_audio_status(); }
const MiyakoBgmBackend *miyako_audio_bgm_backend(void) {
    static const MiyakoBgmBackend backend={bgm_start,bgm_stop,bgm_volume,bgm_status};return &backend;
}
static int sfx_start(void *user,unsigned channel,const char *key,int db) {
    if (!user || !key || channel<1 || channel>2 || strncmp(key,"se/",3)) return -1;
    char normalized[128];
    if (miyako_resource_key(normalized,sizeof(normalized),(const uint8_t *)key,strlen(key)) ||
        strcmp(normalized,key)) return -1;
    char path[512];int n=snprintf(path,sizeof(path),"%s/AdvData/SE/%s",(const char *)user,key+3);
    if (n<0 || (size_t)n>=sizeof(path)) return -1;
    return begin(channel,path,NULL,0,1,db);
}
static int sfx_stop(void *user,unsigned channel) {
    (void)user;return channel>=1 && channel<=2 ? stop(&channels[channel]) : -1;
}
static int sfx_status(void *user,unsigned channel) {
    (void)user;
    return channel>=1 && channel<=2 ? __atomic_load_n(&channels[channel].status,__ATOMIC_ACQUIRE) : -1;
}
const MiyakoSfxBackend *miyako_audio_sfx_backend(void) {
    static const MiyakoSfxBackend backend={sfx_start,sfx_stop,sfx_status};return &backend;
}
static int voice_start(void *user,const char *key,int db) {
    if (!user || !key || strncmp(key,"voice/",6)) return -1;
    char normalized[128],path[512];
    if (miyako_resource_key(normalized,sizeof(normalized),(const uint8_t *)key,strlen(key)) ||
        strcmp(normalized,key)) return -1;
    int n=snprintf(path,sizeof(path),"%s/AdvData/VOICE.DAT",(const char *)user);
    if (n<0 || (size_t)n>=sizeof(path)) return -1;
    return begin(3,path,key,0,1,db);
}
static int voice_stop(void *user) { (void)user;return miyako_audio_voice_stop(); }
static int voice_status(void *user) {
    (void)user;return __atomic_load_n(&channels[3].status,__ATOMIC_ACQUIRE);
}
static int voice_volume(void *user,int db) {
    (void)user;
    if (db>0 || db< -10000 || voice_status(NULL)<0) return -1;
    __atomic_store_n(&channels[3].direct_db,db,__ATOMIC_RELEASE);return 0;
}
const MiyakoVoiceBackend *miyako_audio_voice_backend(void) {
    static const MiyakoVoiceBackend backend={voice_start,voice_stop,voice_volume,voice_status};return &backend;
}
