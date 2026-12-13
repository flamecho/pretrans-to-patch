#include "miyako_prepared_transport_r83.h"
#include <psp2/audioout.h>
#include <psp2/kernel/threadmgr.h>
#include <stdlib.h>
#include <string.h>

struct MiyakoPreparedTransportR83 {
    MiyakoPreparedAudioR79 *audio;
    MiyakoPreparedAudioInfoR79 info;
    SceUID thread;
    int thread_started, thread_joined, port, stop_request, status, fault;
};

static int latch(MiyakoPreparedTransportR83 *transport, int code)
{
    int expected=0;
    __atomic_compare_exchange_n(&transport->fault,&expected,code,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
    return __atomic_load_n(&transport->fault,__ATOMIC_ACQUIRE);
}
static int status_of(const MiyakoPreparedTransportR83 *transport)
{
    int fault=__atomic_load_n(&transport->fault,__ATOMIC_ACQUIRE);
    return fault ? fault : __atomic_load_n(&transport->status,__ATOMIC_ACQUIRE);
}
static int release_port(MiyakoPreparedTransportR83 *transport)
{
    int result=0;
    if (transport->port>=0) {
        if (sceAudioOutOutput(transport->port,NULL)<0) result=latch(transport,MIYAKO_TRANSPORT_DRAIN_R83);
        if (sceAudioOutReleasePort(transport->port)<0) {
            if (!result) result=latch(transport,MIYAKO_TRANSPORT_RELEASE_R83);
            return result;
        }
        transport->port=-1;
    }
    return result;
}
static int worker(void *argument)
{
    MiyakoPreparedTransportR83 *transport=argument;
    int result=0; int16_t samples[2048];
    while (!__atomic_load_n(&transport->stop_request,__ATOMIC_ACQUIRE)) {
        size_t frames=0;
        int got=miyako_prepared_audio_read_r79(transport->audio,samples,1024,&frames);
        if (got<0) { result=latch(transport,MIYAKO_TRANSPORT_READ_R83);break; }
        if (!got) break;
        if (!frames || frames>1024 || sceAudioOutOutput(transport->port,samples)<0) {
            result=latch(transport,MIYAKO_TRANSPORT_OUTPUT_R83);break;
        }
    }
    if (transport->port>=0) {
        int released=release_port(transport);
        if (!result) result=released;
    }
    __atomic_store_n(&transport->status,result,__ATOMIC_RELEASE);
    return sceKernelExitThread(0);
}
static int valid_info(const MiyakoPreparedAudioInfoR79 *info)
{
    return info && info->kind>=MIYAKO_PREPARED_BGM_R79 && info->kind<=MIYAKO_PREPARED_VOICE_R79 &&
        info->pcm.sample_rate>=8000 && info->pcm.sample_rate<=48000 && info->pcm.channels>=1 &&
        info->pcm.channels<=2 && info->pcm.bits==16 && info->pcm.block_align==info->pcm.channels*2 &&
        info->pcm.data_bytes && info->pcm.data_bytes%info->pcm.block_align==0;
}
int miyako_prepared_transport_start_r83(MiyakoPreparedAudioR79 **audio,int gain,MiyakoPreparedTransportR83 **output)
{
    if (!audio || !*audio || !output || *output || gain<0 || gain>SCE_AUDIO_VOLUME_0DB) return MIYAKO_TRANSPORT_INVALID_R83;
    MiyakoPreparedAudioInfoR79 info;
    if (miyako_prepared_audio_info_r79(*audio,&info) || !valid_info(&info)) return MIYAKO_TRANSPORT_INVALID_R83;
    MiyakoPreparedTransportR83 *candidate=calloc(1,sizeof(*candidate));
    if (!candidate) return MIYAKO_TRANSPORT_BUSY_R83;
    candidate->audio=*audio;candidate->info=info;candidate->thread=-1;candidate->port=-1;
    candidate->port=sceAudioOutOpenPort(info.kind==MIYAKO_PREPARED_BGM_R79 ? SCE_AUDIO_OUT_PORT_TYPE_BGM : SCE_AUDIO_OUT_PORT_TYPE_MAIN,
        1024,info.pcm.sample_rate,info.pcm.channels==1 ? SCE_AUDIO_OUT_MODE_MONO : SCE_AUDIO_OUT_MODE_STEREO);
    if (candidate->port<0) { free(candidate);return MIYAKO_TRANSPORT_PORT_R83; }
    int levels[2]={gain,gain};
    if (sceAudioOutSetVolume(candidate->port,SCE_AUDIO_VOLUME_FLAG_L_CH|SCE_AUDIO_VOLUME_FLAG_R_CH,levels)<0) {
        (void)release_port(candidate);free(candidate);return MIYAKO_TRANSPORT_VOLUME_R83;
    }
    candidate->thread=sceKernelCreateThread("miyako_prepared_audio",worker,0x10000100,0x10000,0,0,NULL);
    if (candidate->thread<0) { candidate->thread=-1;(void)release_port(candidate);free(candidate);return MIYAKO_TRANSPORT_THREAD_R83; }
    if (sceKernelStartThread(candidate->thread,0,NULL)<0) {
        (void)latch(candidate,MIYAKO_TRANSPORT_START_R83);
        (void)miyako_prepared_transport_stop_r83(&candidate);
        return MIYAKO_TRANSPORT_START_R83;
    }
    candidate->thread_started=1;__atomic_store_n(&candidate->status,1,__ATOMIC_RELEASE);
    *audio=NULL;*output=candidate;return 0;
}
int miyako_prepared_transport_stop_r83(MiyakoPreparedTransportR83 **transport)
{
    if (!transport || !*transport || (*transport)->audio==NULL) return 0;
    MiyakoPreparedTransportR83 *candidate=*transport;
    __atomic_store_n(&candidate->stop_request,1,__ATOMIC_RELEASE);
    if (candidate->thread>=0 && !candidate->thread_started) {
        if (sceKernelDeleteThread(candidate->thread)<0) return latch(candidate,MIYAKO_TRANSPORT_DELETE_R83);
        candidate->thread=-1;candidate->thread_joined=0;
    }
    if (candidate->thread>=0 && !candidate->thread_joined) {
        if (sceKernelWaitThreadEnd(candidate->thread,NULL,NULL)<0) return latch(candidate,MIYAKO_TRANSPORT_WAIT_R83);
        candidate->thread_joined=1;
    }
    int result=release_port(candidate);
    if (result) return status_of(candidate);
    if (candidate->thread>=0) {
        if (sceKernelDeleteThread(candidate->thread)<0) return latch(candidate,MIYAKO_TRANSPORT_DELETE_R83);
        candidate->thread=-1;candidate->thread_started=candidate->thread_joined=0;
    }
    miyako_prepared_audio_dispose_r79(&candidate->audio);
    int final=status_of(candidate);free(candidate);*transport=NULL;return final;
}
int miyako_prepared_transport_status_r83(const MiyakoPreparedTransportR83 *transport)
{
    return transport ? status_of(transport) : 0;
}
