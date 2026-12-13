#include "vita_movie.h"
#include "miyako_movie_asset.h"
#include <psp2/avplayer.h>
#include <psp2/audioout.h>
#include <psp2/kernel/sysmem.h>
#include <psp2/kernel/threadmgr.h>
#include <psp2/sysmodule.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* External prepared H.264/AAC only. Native WMV/WMA decoding is not claimed.
   No player frame pointer survives a GetVideoData call or player shutdown. */
enum { TEXTURES=16, TEXTURE_LIMIT=32*1024*1024, FRAME_BYTES=1024*576*4 };
typedef struct { SceUID id; uint8_t *base; size_t bytes; } Texture;
static struct {
    SceAvPlayerHandle handle;
    SceUID thread;
    int module, thread_started, stop_request, audio_status, audio_port, memory_fault;
    int saw_active, saw_video, clock_ready;
    unsigned audio_frames;
    uint64_t first_ms, last_video_ms;
    MiyakoSurface cached;
    Texture textures[TEXTURES];
    size_t texture_bytes;
    int lock;
} player={.handle=-1,.thread=-1,.audio_port=-1};

static void lock_textures(void) {
    while (__atomic_exchange_n(&player.lock,1,__ATOMIC_ACQUIRE)) sceKernelDelayThread(100);
}
static void unlock_textures(void) { __atomic_store_n(&player.lock,0,__ATOMIC_RELEASE); }
static int power_two(uint32_t n) { return n && !(n&(n-1)); }
static void *allocate(void *user,uint32_t alignment,uint32_t bytes) {
    (void)user;
    if (!bytes || bytes>32*1024*1024 || !power_two(alignment) || alignment>1024*1024) return NULL;
    if (alignment<sizeof(void *)) alignment=sizeof(void *);
    return memalign(alignment,bytes);
}
static void deallocate(void *user,void *ptr) { (void)user;free(ptr); }
static void *allocate_texture(void *user,uint32_t alignment,uint32_t bytes) {
    (void)user;
    if (!bytes || bytes>TEXTURE_LIMIT || !power_two(alignment) || alignment>0x40000) return NULL;
    size_t rounded=((size_t)bytes+0x3ffff)&~(size_t)0x3ffff;
    lock_textures();
    unsigned slot=0;
    while (slot<TEXTURES && player.textures[slot].base) ++slot;
    if (slot==TEXTURES || rounded>TEXTURE_LIMIT-player.texture_bytes) { unlock_textures();return NULL; }
    SceUID id=sceKernelAllocMemBlock("miyako_video",SCE_KERNEL_MEMBLOCK_TYPE_USER_CDRAM_RW,rounded,NULL);
    void *base=NULL;
    if (id<0 || sceKernelGetMemBlockBase(id,&base)<0 || !base || ((uintptr_t)base&(alignment-1))) {
        if (id>=0) sceKernelFreeMemBlock(id);
        unlock_textures();return NULL;
    }
    player.textures[slot]=(Texture){id,base,rounded};player.texture_bytes+=rounded;
    unlock_textures();return base;
}
static void deallocate_texture(void *user,void *ptr) {
    (void)user;
    if (!ptr) return;
    lock_textures();
    unsigned slot=0;
    while (slot<TEXTURES && player.textures[slot].base!=ptr) ++slot;
    if (slot==TEXTURES || sceKernelFreeMemBlock(player.textures[slot].id)<0)
        __atomic_store_n(&player.memory_fault,1,__ATOMIC_RELEASE);
    else {
        player.texture_bytes-=player.textures[slot].bytes;
        memset(&player.textures[slot],0,sizeof(Texture));
    }
    unlock_textures();
}
static int owns_frame(const uint8_t *ptr,size_t bytes) {
    int found=0;
    lock_textures();
    for (unsigned i=0;i<TEXTURES;++i) {
        Texture *t=&player.textures[i];
        if (t->base && (uintptr_t)ptr>=(uintptr_t)t->base &&
            (uintptr_t)ptr-(uintptr_t)t->base<=t->bytes &&
            bytes<=t->bytes-((uintptr_t)ptr-(uintptr_t)t->base)) { found=1;break; }
    }
    unlock_textures();return found;
}
static int audio_worker(SceSize args,void *argp) {
    (void)args;(void)argp;
    int result=0,seen=0;
    size_t filled=0;
    int16_t output[2048];
    while (!__atomic_load_n(&player.stop_request,__ATOMIC_ACQUIRE)) {
        SceAvPlayerFrameInfo frame;
        memset(&frame,0,sizeof(frame));
        int got=sceAvPlayerGetAudioData(player.handle,&frame);
        if (got) {
            SceAvPlayerAudio *a=&frame.details.audio;
            if (got<0 || !frame.pData || a->channelCount!=2 || a->sampleRate!=44100 ||
                !a->size || a->size>65536 || a->size%4) { result=-1;break; }
            if (player.audio_port<0) {
                player.audio_port=sceAudioOutOpenPort(SCE_AUDIO_OUT_PORT_TYPE_BGM,1024,44100,SCE_AUDIO_OUT_MODE_STEREO);
                if (player.audio_port<0) { result=-2;break; }
                int levels[2]={SCE_AUDIO_VOLUME_0DB,SCE_AUDIO_VOLUME_0DB};
                if (sceAudioOutSetVolume(player.audio_port,3,levels)<0) { result=-3;break; }
            }
            seen=1;
            const uint8_t *input=frame.pData;size_t bytes=a->size;
            while (bytes && !__atomic_load_n(&player.stop_request,__ATOMIC_ACQUIRE)) {
                size_t take=sizeof(output)-filled;if (take>bytes) take=bytes;
                memcpy((uint8_t *)output+filled,input,take);input+=take;bytes-=take;filled+=take;
                if (filled==sizeof(output)) {
                    if (sceAudioOutOutput(player.audio_port,output)<0) { result=-4;break; }
                    __atomic_add_fetch(&player.audio_frames,1024,__ATOMIC_RELEASE);filled=0;
                }
            }
            if (result) break;
        } else if (seen && !sceAvPlayerIsActive(player.handle)) {
            if (filled) {
                memset((uint8_t *)output+filled,0,sizeof(output)-filled);
                if (sceAudioOutOutput(player.audio_port,output)<0) result=-4;
                else __atomic_add_fetch(&player.audio_frames,(unsigned)(filled/4),__ATOMIC_RELEASE);
            }
            break;
        } else sceKernelDelayThread(1000);
    }
    if (player.audio_port>=0) {
        if (sceAudioOutOutput(player.audio_port,NULL)<0) result=-4;
        if (sceAudioOutReleasePort(player.audio_port)<0) result=-5;
        else player.audio_port=-1;
    }
    __atomic_store_n(&player.audio_status,result,__ATOMIC_RELEASE);
    return sceKernelExitThread(0);
}
static int stop(void *user) {
    (void)user;
    int result=0;
    if (player.thread>=0) {
        __atomic_store_n(&player.stop_request,1,__ATOMIC_RELEASE);
        if (player.thread_started && sceKernelWaitThreadEnd(player.thread,NULL,NULL)<0) return -1;
        if (sceKernelDeleteThread(player.thread)<0) return -1;
        player.thread=-1;player.thread_started=0;
        if (__atomic_load_n(&player.audio_status,__ATOMIC_ACQUIRE)<0) result=-1;
    }
    if (player.audio_port>=0) {
        if (sceAudioOutReleasePort(player.audio_port)<0) return -1;
        player.audio_port=-1;result=-1;
    }
    if (player.handle>=0) {
        if (sceAvPlayerIsActive(player.handle) && sceAvPlayerStop(player.handle)<0) result=-1;
        if (sceAvPlayerClose(player.handle)<0) return -1;
        player.handle=-1;
    }
    /* After successful Close no decoder owns these blocks. A callback failure
       is reported even if a final release succeeds. */
    for (unsigned i=0;i<TEXTURES;++i) if (player.textures[i].base) {
        if (sceKernelFreeMemBlock(player.textures[i].id)<0) return -1;
        memset(&player.textures[i],0,sizeof(Texture));result=-1;
    }
    player.texture_bytes=0;
    if (__atomic_load_n(&player.memory_fault,__ATOMIC_ACQUIRE)) result=-1;
    if (player.module) {
        if (sceSysmoduleUnloadModule(SCE_SYSMODULE_AVPLAYER)<0) return -1;
        player.module=0;
    }
    free(player.cached.pixels);memset(&player.cached,0,sizeof(player.cached));
    return result;
}
static int start(void *user,const char *key) {
    const char *root=user;
    if (!root || !key || strcmp(key,"movie/miyako.wmv") || player.handle>=0 ||
        player.thread>=0 || player.module || player.cached.pixels || player.texture_bytes) return -1;
    char path[512];
    int n=snprintf(path,sizeof(path),"%s/port_media/movie/miyako.mp4",root);
    if (n<0 || (size_t)n>=sizeof(path)) return -1;
    FILE *file=fopen(path,"rb");if (!file) return -1;
    uint8_t header[12];int valid=fread(header,1,sizeof(header),file)==sizeof(header) &&
        !memcmp(header+4,"ftyp",4) && !fseek(file,0,SEEK_END) && ftell(file)==MIYAKO_MOVIE_FILE_BYTES;
    if (fclose(file)) valid=0;
    if (!valid) return -1;
    player.cached=(MiyakoSurface){calloc(1,FRAME_BYTES),1024,576,4096};
    if (!player.cached.pixels) return -1;
    for (size_t i=3;i<FRAME_BYTES;i+=4) player.cached.pixels[i]=255;
    player.saw_active=player.saw_video=player.clock_ready=0;player.last_video_ms=0;
    __atomic_store_n(&player.stop_request,0,__ATOMIC_RELEASE);
    __atomic_store_n(&player.audio_status,1,__ATOMIC_RELEASE);
    __atomic_store_n(&player.audio_frames,0,__ATOMIC_RELEASE);
    __atomic_store_n(&player.memory_fault,0,__ATOMIC_RELEASE);
    if (sceSysmoduleLoadModule(SCE_SYSMODULE_AVPLAYER)<0) goto failed;
    player.module=1;
    SceAvPlayerInitData init;
    memset(&init,0,sizeof(init));
    init.memoryReplacement.allocate=allocate;init.memoryReplacement.deallocate=deallocate;
    init.memoryReplacement.allocateTexture=allocate_texture;init.memoryReplacement.deallocateTexture=deallocate_texture;
    init.basePriority=0x10000100;init.numOutputVideoFrameBuffers=3;init.autoStart=1;
    player.handle=sceAvPlayerInit(&init);
    if (player.handle<0 || sceAvPlayerSetLooping(player.handle,0)<0 || sceAvPlayerAddSource(player.handle,path)<0) goto failed;
    player.thread=sceKernelCreateThread("miyako_movie_audio",audio_worker,0x10000100,0x10000,0,0,NULL);
    if (player.thread<0) goto failed;
    if (sceKernelStartThread(player.thread,0,NULL)<0) {
        if (sceKernelDeleteThread(player.thread)<0) return -1;
        player.thread=-1;goto failed;
    }
    player.thread_started=1;
    return 0;
failed:
    (void)stop(user);return -1;
}
static int poll(void *user,uint64_t now_ms) {
    (void)user;
    if (player.handle<0 || __atomic_load_n(&player.audio_status,__ATOMIC_ACQUIRE)<0 ||
        __atomic_load_n(&player.memory_fault,__ATOMIC_ACQUIRE)) return -1;
    if (!player.clock_ready) { player.first_ms=now_ms;player.clock_ready=1; }
    if (now_ms<player.first_ms || now_ms-player.first_ms>MIYAKO_MOVIE_DURATION_MS+15000u) return -1;
    SceAvPlayerFrameInfo frame;
    memset(&frame,0,sizeof(frame));
    int got=sceAvPlayerGetVideoData(player.handle,&frame);
    if (got) {
        if (got<0 || frame.details.video.width!=960 || frame.details.video.height!=544 ||
            !frame.pData || !owns_frame(frame.pData,960*544*3/2) ||
            (player.saw_video && frame.timeStamp<player.last_video_ms) ||
            miyako_movie_nv12(&player.cached,frame.pData,frame.pData+960*544,960,544,960,960)) return -1;
        player.saw_video=1;player.last_video_ms=frame.timeStamp;
    }
    int active=sceAvPlayerIsActive(player.handle);
    if (active<0) return -1;
    if (active) player.saw_active=1;
    if (!active && player.saw_active && player.saw_video && !got &&
        !__atomic_load_n(&player.audio_status,__ATOMIC_ACQUIRE)) {
        unsigned frames=__atomic_load_n(&player.audio_frames,__ATOMIC_ACQUIRE);
        if (player.last_video_ms+2500u<MIYAKO_MOVIE_DURATION_MS || frames<44100u*130u) return -1;
        return 0;
    }
    if (!player.saw_video && now_ms-player.first_ms>=10000) return -1;
    return 1;
}
static int frame(void *user,MiyakoSurface *destination) {
    (void)user;
    if (!destination || !destination->pixels || !player.cached.pixels ||
        destination->width!=1024 || destination->height!=576 || destination->stride<4096) return -1;
    for (unsigned y=0;y<576;++y)
        memcpy(destination->pixels+(size_t)y*destination->stride,player.cached.pixels+y*4096,4096);
    return 0;
}
const MiyakoMovieBackend *miyako_vita_movie_backend(void) {
    static const MiyakoMovieBackend backend={start,poll,frame,stop};return &backend;
}
