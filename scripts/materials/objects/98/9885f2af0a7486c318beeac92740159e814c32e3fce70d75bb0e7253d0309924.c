#include "vita_movie_verified_r81.h"
#include "miyako_movie_file_bridge_r80.h"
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
typedef struct { SceUID id; uint8_t *base; size_t bytes; int owned; } Texture;
static MiyakoMovieFileBridgeR80 verified_bridge;
static MiyakoMovieFileReplacementR80 verified_replacement;
static int verified_bridge_active;

static int release_verified_bridge(void) {
    if (!verified_bridge_active) return 0;
    unsigned bridge_open = 0;
    int bridge_fault = 0;
    if (miyako_movie_file_bridge_observe_r80(&verified_bridge, &bridge_open, &bridge_fault) < 0) return -1;
    (void)bridge_fault;
    if (bridge_open) return -1;
    verified_bridge_active = 0;
    memset(&verified_bridge, 0, sizeof(verified_bridge));
    memset(&verified_replacement, 0, sizeof(verified_replacement));
    return 0;
}

static struct {
    SceAvPlayerHandle handle;
    SceUID thread;
    int module, thread_started, thread_joined, stop_request, audio_status, audio_port, memory_fault,fault;
    int saw_active, saw_video, clock_ready;
    unsigned audio_frames;
    uint64_t first_ms, last_video_ms;
    MiyakoSurface cached;
    Texture textures[TEXTURES];
    size_t texture_bytes;
    int lock;
} player={.handle=-1,.thread=-1,.audio_port=-1};

enum {
    MOV_CD_ALLOC=-201,MOV_CD_BASE=-202,MOV_CD_FREE=-203,
    MOV_THREAD_CREATE=-204,MOV_THREAD_START=-205,MOV_THREAD_WAIT=-206,MOV_THREAD_DELETE=-207,
    MOV_AUDIO_PACKET=-208,MOV_AUDIO_OPEN=-209,MOV_AUDIO_VOLUME=-210,MOV_AUDIO_OUTPUT=-211,
    MOV_AUDIO_DRAIN=-212,MOV_AUDIO_RELEASE=-213,MOV_AV_INIT=-214,MOV_AV_LOOP=-215,
    MOV_AV_SOURCE=-216,MOV_AV_ACTIVE=-217,MOV_AV_STOP=-218,MOV_AV_CLOSE=-219,
    MOV_MODULE_LOAD=-220,MOV_MODULE_UNLOAD=-221,MOV_FRAME=-222,MOV_CLOCK=-223,
    MOV_ALLOC=-224,MOV_TRACK=-225
};
/* First error is atomic/sticky across worker, callbacks and scheduler. Stop
   may retry retained owners, but never makes a failed session playable again. */
static int failed(int code) {
    int expected=0;
    __atomic_compare_exchange_n(&player.fault,&expected,code,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
    return __atomic_load_n(&player.fault,__ATOMIC_ACQUIRE);
}
static int prior_error(void) { return __atomic_load_n(&player.fault,__ATOMIC_ACQUIRE); }

static void lock_textures(void) {
    while (__atomic_exchange_n(&player.lock,1,__ATOMIC_ACQUIRE)) sceKernelDelayThread(100);
}
static void unlock_textures(void) { __atomic_store_n(&player.lock,0,__ATOMIC_RELEASE); }
static int power_two(uint32_t n) { return n && !(n&(n-1)); }
static void *allocate(void *user,uint32_t alignment,uint32_t bytes) {
    (void)user;
    if (!bytes || bytes>32*1024*1024 || !power_two(alignment) || alignment>1024*1024) return NULL;
    if (alignment<sizeof(void *)) alignment=sizeof(void *);
    void *result=memalign(alignment,bytes);
    if (!result) (void)failed(MOV_ALLOC);
    return result;
}
static void deallocate(void *user,void *ptr) { (void)user;free(ptr); }
static void *allocate_texture(void *user,uint32_t alignment,uint32_t bytes) {
    (void)user;
    if (!bytes || bytes>TEXTURE_LIMIT || !power_two(alignment) || alignment>0x40000 || prior_error()) return NULL;
    size_t rounded=((size_t)bytes+0x3ffff)&~(size_t)0x3ffff;
    lock_textures();
    unsigned slot=0;
    while (slot<TEXTURES && player.textures[slot].owned) ++slot;
    if (slot==TEXTURES || rounded>TEXTURE_LIMIT-player.texture_bytes) { unlock_textures();return NULL; }
    SceUID id=sceKernelAllocMemBlock("miyako_video",SCE_KERNEL_MEMBLOCK_TYPE_USER_CDRAM_RW,rounded,NULL);
    if (id<0) { (void)failed(MOV_CD_ALLOC);unlock_textures();return NULL; }
    /* Record the ID BEFORE asking for its base. Failed base/free must not
       lose an acquired block or make that table slot available again. */
    player.textures[slot]=(Texture){id,NULL,rounded,1};player.texture_bytes+=rounded;
    void *base=NULL;
    if (sceKernelGetMemBlockBase(id,&base)<0 || !base || ((uintptr_t)base&(alignment-1))) {
        (void)failed(MOV_CD_BASE);
        if (sceKernelFreeMemBlock(id)<0) (void)failed(MOV_CD_FREE);
        else { player.texture_bytes-=rounded;memset(&player.textures[slot],0,sizeof(Texture)); }
        unlock_textures();return NULL;
    }
    player.textures[slot].base=base;
    unlock_textures();return base;
}
static void deallocate_texture(void *user,void *ptr) {
    (void)user;
    if (!ptr) return;
    lock_textures();
    unsigned slot=0;
    while (slot<TEXTURES && (!player.textures[slot].owned || player.textures[slot].base!=ptr)) ++slot;
    if (slot==TEXTURES || sceKernelFreeMemBlock(player.textures[slot].id)<0) {
        __atomic_store_n(&player.memory_fault,1,__ATOMIC_RELEASE);
        (void)failed(slot==TEXTURES ? MOV_TRACK : MOV_CD_FREE);
    }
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
        if (t->owned && t->base && (uintptr_t)ptr>=(uintptr_t)t->base &&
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
                !a->size || a->size>65536 || a->size%4) { result=failed(MOV_AUDIO_PACKET);break; }
            if (player.audio_port<0) {
                player.audio_port=sceAudioOutOpenPort(SCE_AUDIO_OUT_PORT_TYPE_BGM,1024,44100,SCE_AUDIO_OUT_MODE_STEREO);
                if (player.audio_port<0) { result=failed(MOV_AUDIO_OPEN);break; }
                int levels[2]={SCE_AUDIO_VOLUME_0DB,SCE_AUDIO_VOLUME_0DB};
                if (sceAudioOutSetVolume(player.audio_port,3,levels)<0) { result=failed(MOV_AUDIO_VOLUME);break; }
            }
            seen=1;
            const uint8_t *input=frame.pData;size_t bytes=a->size;
            while (bytes && !__atomic_load_n(&player.stop_request,__ATOMIC_ACQUIRE)) {
                size_t take=sizeof(output)-filled;if (take>bytes) take=bytes;
                memcpy((uint8_t *)output+filled,input,take);input+=take;bytes-=take;filled+=take;
                if (filled==sizeof(output)) {
                    if (sceAudioOutOutput(player.audio_port,output)<0) { result=failed(MOV_AUDIO_OUTPUT);break; }
                    __atomic_add_fetch(&player.audio_frames,1024,__ATOMIC_RELEASE);filled=0;
                }
            }
            if (result) break;
        } else if (seen) {
            int active=sceAvPlayerIsActive(player.handle);
            if (active<0) { result=failed(MOV_AV_ACTIVE);break; }
            if (!active) {
                if (filled) {
                    memset((uint8_t *)output+filled,0,sizeof(output)-filled);
                    if (sceAudioOutOutput(player.audio_port,output)<0) result=failed(MOV_AUDIO_OUTPUT);
                    else __atomic_add_fetch(&player.audio_frames,(unsigned)(filled/4),__ATOMIC_RELEASE);
                }
                break;
            }
            sceKernelDelayThread(1000);
        } else sceKernelDelayThread(1000);
    }
    if (player.audio_port>=0) {
        if (sceAudioOutOutput(player.audio_port,NULL)<0) result=failed(MOV_AUDIO_DRAIN);
        if (sceAudioOutReleasePort(player.audio_port)<0) result=failed(MOV_AUDIO_RELEASE);
        else player.audio_port=-1;
    }
    __atomic_store_n(&player.audio_status,result,__ATOMIC_RELEASE);
    return sceKernelExitThread(0);
}
static int stop(void *user) {
    (void)user;
    __atomic_store_n(&player.stop_request,1,__ATOMIC_RELEASE);
    if (player.thread>=0 && !player.thread_started) {
        if (sceKernelDeleteThread(player.thread)<0) return failed(MOV_THREAD_DELETE);
        player.thread=-1;player.thread_joined=0;
    }
    if (player.thread>=0 && !player.thread_joined) {
        if (sceKernelWaitThreadEnd(player.thread,NULL,NULL)<0) return failed(MOV_THREAD_WAIT);
        player.thread_joined=1;
    }
    /* Only after the worker has ended/cancelled may main release its port. */
    if (player.audio_port>=0) {
        if (sceAudioOutOutput(player.audio_port,NULL)<0) (void)failed(MOV_AUDIO_DRAIN);
        if (sceAudioOutReleasePort(player.audio_port)<0) return failed(MOV_AUDIO_RELEASE);
        player.audio_port=-1;
    }
    if (player.thread>=0) {
        if (sceKernelDeleteThread(player.thread)<0) return failed(MOV_THREAD_DELETE);
        player.thread=-1;player.thread_started=player.thread_joined=0;
    }
    if (player.handle>=0) {
        int active=sceAvPlayerIsActive(player.handle);
        if (active<0) return failed(MOV_AV_ACTIVE);
        if (active && sceAvPlayerStop(player.handle)<0) return failed(MOV_AV_STOP);
        if (sceAvPlayerClose(player.handle)<0) return failed(MOV_AV_CLOSE);
        player.handle=-1;
    }
    /* Close acknowledged: no decoder owns these blocks. Include IDs whose
       GetMemBlockBase failed and therefore never obtained a usable base. */
    for (unsigned i=0;i<TEXTURES;++i) if (player.textures[i].owned) {
        if (sceKernelFreeMemBlock(player.textures[i].id)<0) return failed(MOV_CD_FREE);
        player.texture_bytes-=player.textures[i].bytes;
        memset(&player.textures[i],0,sizeof(Texture));
    }
    if (player.texture_bytes) return failed(MOV_TRACK);
    if (player.module) {
        if (sceSysmoduleUnloadModule(SCE_SYSMODULE_AVPLAYER)<0) return failed(MOV_MODULE_UNLOAD);
        player.module=0;
    }
    free(player.cached.pixels);memset(&player.cached,0,sizeof(player.cached));
    if (release_verified_bridge() < 0) return failed(MOV_TRACK);
    return prior_error();
}
static int start(void *user, const char *key) {
    MiyakoVerifiedMovieUserR81 *context = user;
    if (prior_error()) return prior_error();
    if (!context || !context->source || !context->chunk_work || !context->request_work ||
        context->request_work_size < MIYAKO_MOVIE_FILE_MAX_READ_R80 || !key ||
        strcmp(key, "movie/miyako.wmv") || player.handle >= 0 || player.thread >= 0 ||
        player.audio_port >= 0 || player.module || player.cached.pixels || player.texture_bytes || verified_bridge_active)
        return -1;
    memset(&verified_bridge, 0, sizeof(verified_bridge));
    int result = miyako_movie_file_bridge_init_r80(&verified_bridge, context->source,
        context->chunk_work, context->request_work, context->request_work_size);
    if (result) return result;
    result = miyako_movie_file_bridge_replacement_r80(&verified_bridge, &verified_replacement);
    if (result) { memset(&verified_bridge, 0, sizeof(verified_bridge)); return result; }
    verified_bridge_active = 1;
    player.cached = (MiyakoSurface){calloc(1, FRAME_BYTES), 1024, 576, 4096};
    if (!player.cached.pixels) { (void)failed(MOV_ALLOC); goto cleanup; }
    for (size_t i = 3; i < FRAME_BYTES; i += 4) player.cached.pixels[i] = 255;
    player.saw_active = player.saw_video = player.clock_ready = 0; player.last_video_ms = 0;
    __atomic_store_n(&player.stop_request, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&player.audio_status, 1, __ATOMIC_RELEASE);
    __atomic_store_n(&player.audio_frames, 0, __ATOMIC_RELEASE);
    if (sceSysmoduleLoadModule(SCE_SYSMODULE_AVPLAYER) < 0) { (void)failed(MOV_MODULE_LOAD); goto cleanup; }
    player.module = 1;
    SceAvPlayerInitData init;
    memset(&init, 0, sizeof(init));
    init.memoryReplacement.allocate = allocate; init.memoryReplacement.deallocate = deallocate;
    init.memoryReplacement.allocateTexture = allocate_texture; init.memoryReplacement.deallocateTexture = deallocate_texture;
    init.fileReplacement.objectPointer = verified_replacement.objectPointer;
    init.fileReplacement.open = (SceAvPlayerOpenFile)verified_replacement.open;
    init.fileReplacement.close = (SceAvPlayerCloseFile)verified_replacement.close;
    init.fileReplacement.readOffset = (SceAvPlayerReadOffsetFile)verified_replacement.readOffset;
    init.fileReplacement.size = (SceAvPlayerSizeFile)verified_replacement.size;
    init.basePriority = 0x10000100; init.numOutputVideoFrameBuffers = 3; init.autoStart = 1;
    player.handle = sceAvPlayerInit(&init);
    if (player.handle < 0) { player.handle = -1; (void)failed(MOV_AV_INIT); goto cleanup; }
    if (sceAvPlayerSetLooping(player.handle, 0) < 0) { (void)failed(MOV_AV_LOOP); goto cleanup; }
    if (sceAvPlayerAddSource(player.handle, "miyako.mp4") < 0) { (void)failed(MOV_AV_SOURCE); goto cleanup; }
    player.thread = sceKernelCreateThread("miyako_movie_audio", audio_worker, 0x10000100, 0x10000, 0, 0, NULL);
    if (player.thread < 0) { player.thread = -1; (void)failed(MOV_THREAD_CREATE); goto cleanup; }
    if (sceKernelStartThread(player.thread, 0, NULL) < 0) { (void)failed(MOV_THREAD_START); goto cleanup; }
    player.thread_started = 1;
    return 0;
cleanup:
    (void)stop(user); return prior_error();
}
static int poll(void *user,uint64_t now_ms) {
    (void)user;
    if (prior_error()) return prior_error();
    if (player.handle<0 || __atomic_load_n(&player.audio_status,__ATOMIC_ACQUIRE)<0 ||
        __atomic_load_n(&player.memory_fault,__ATOMIC_ACQUIRE)) return -1;
    if (!player.clock_ready) { player.first_ms=now_ms;player.clock_ready=1; }
    if (now_ms<player.first_ms || now_ms-player.first_ms>MIYAKO_MOVIE_DURATION_MS+15000u) return failed(MOV_CLOCK);
    SceAvPlayerFrameInfo frame;
    memset(&frame,0,sizeof(frame));
    int got=sceAvPlayerGetVideoData(player.handle,&frame);
    if (got) {
        if (got<0 || frame.details.video.width!=960 || frame.details.video.height!=544 ||
            !frame.pData || !owns_frame(frame.pData,960*544*3/2) ||
            (player.saw_video && frame.timeStamp<player.last_video_ms) ||
            miyako_movie_nv12(&player.cached,frame.pData,frame.pData+960*544,960,544,960,960)) return failed(MOV_FRAME);
        player.saw_video=1;player.last_video_ms=frame.timeStamp;
    }
    int active=sceAvPlayerIsActive(player.handle);
    if (active<0) return failed(MOV_AV_ACTIVE);
    if (active) player.saw_active=1;
    if (!active && player.saw_active && player.saw_video && !got &&
        !__atomic_load_n(&player.audio_status,__ATOMIC_ACQUIRE)) {
        unsigned frames=__atomic_load_n(&player.audio_frames,__ATOMIC_ACQUIRE);
        if (player.last_video_ms+2500u<MIYAKO_MOVIE_DURATION_MS || frames<44100u*130u) return failed(MOV_FRAME);
        return 0;
    }
    if (!player.saw_video && now_ms-player.first_ms>=10000) return failed(MOV_CLOCK);
    return 1;
}
static int frame(void *user,MiyakoSurface *destination) {
    (void)user;
    if (prior_error()) return prior_error();
    if (!destination || !destination->pixels || !player.cached.pixels ||
        destination->width!=1024 || destination->height!=576 || destination->stride<4096) return -1;
    for (unsigned y=0;y<576;++y)
        memcpy(destination->pixels+(size_t)y*destination->stride,player.cached.pixels+y*4096,4096);
    return 0;
}
const MiyakoMovieBackend *miyako_vita_movie_backend_verified_r81(void) {
    static const MiyakoMovieBackend backend={start,poll,frame,stop};return &backend;
}
