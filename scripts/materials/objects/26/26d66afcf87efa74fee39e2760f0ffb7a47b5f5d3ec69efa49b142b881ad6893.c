#include "miyako_scene.h"
#include <limits.h>
#include <stdlib.h>
#include <string.h>

static void release_image(MiyakoScene *scene, MiyakoImageSlot *slot) {
    if (slot->image.pixels) {
        scene->resident_bytes -= (size_t)slot->image.stride * slot->image.height;
        free(slot->image.pixels);
    }
    memset(slot, 0, sizeof(*slot));
}
static void release_slot(MiyakoScene *scene, unsigned index) { release_image(scene, &scene->slots[index]); }

void miyako_scene_init(MiyakoScene *scene, MiyakoVm *vm, MiyakoSceneLoad load, void *user) {
    memset(scene, 0, sizeof(*scene));
    miyako_display_init(&scene->display, vm);
    miyako_ui_init(&scene->ui, vm);
    miyako_menu_init(&scene->menu);
    scene->load = load; scene->load_user = user; scene->opacity = 16;
    miyako_sakura_init(&scene->sakura,1);
    miyako_breakup_init(&scene->breakup,1);
}

void miyako_scene_free(MiyakoScene *scene) {
    if (!scene) return;
    if (scene->sakura.image.pixels)
        scene->resident_bytes-=(size_t)scene->sakura.image.stride*scene->sakura.image.height;
    miyako_sakura_stop(&scene->sakura);
    scene->animation_gate=0;
    if (scene->breakup.screen.pixels)
        scene->resident_bytes-=(size_t)scene->breakup.screen.stride*scene->breakup.screen.height;
    if (scene->breakup.mask.pixels)
        scene->resident_bytes-=(size_t)scene->breakup.mask.stride*scene->breakup.mask.height;
    miyako_breakup_free(&scene->breakup);
    if (miyako_movie_close(&scene->movie) && scene->display.vm) scene->display.vm->error=-98;
    /* The frontend also checks close errors before transitions. */
    if (miyako_bgm_close(&scene->bgm) && scene->display.vm) scene->display.vm->error=-91;
    if (miyako_sfx_close(&scene->sfx) && scene->display.vm) scene->display.vm->error=-94;
    if (miyako_voice_close(&scene->voice) && scene->display.vm) scene->display.vm->error=-130;
    for (unsigned i = 0; i < MIYAKO_SCENE_SLOTS; ++i) release_slot(scene, i);
    release_image(scene, &scene->backlog);
    release_image(scene, &scene->winset_back);
    miyako_timeline_free(&scene->timeline);
    memset(&scene->title,0,sizeof(scene->title));
    memset(&scene->sound_wait,0,sizeof(scene->sound_wait));
    scene->sound_wait_skip_allowed=0;
    free(scene->checkpoint);scene->checkpoint=NULL;
    scene->checkpoint_gate=scene->checkpoint_captures=0;
    miyako_menu_init(&scene->menu);
    for (unsigned i=0;i<scene->script_count;++i) {
        if (scene->scripts[i].owned) {
            if (scene->display.vm && scene->display.vm->mes.bytes==scene->scripts[i].mes.bytes)
                memset(&scene->display.vm->mes,0,sizeof(scene->display.vm->mes));
            free((void *)scene->scripts[i].mes.bytes);
        }
    }
    memset(scene->scripts,0,sizeof(scene->scripts));
    scene->script_count=0;scene->script_bytes=0;scene->script_load=NULL;
    /* Invalidate retained views before a caller can free its initial MES. */
    memset(scene->display.template_counts,0,sizeof(scene->display.template_counts));
    memset(scene->display.counts,0,sizeof(scene->display.counts));
    memset(scene->ui.template_counts,0,sizeof(scene->ui.template_counts));
    scene->ui.count=0;scene->ui.current=-1;
    if (scene->display.vm) scene->display.vm->timed_waiting = 0;
    if (scene->display.vm) scene->display.vm->interaction_waiting = 0;
    if (scene->display.vm && scene->display.vm->system_user == scene) {
        scene->display.vm->system_user = NULL;
        scene->display.vm->system_read = NULL;
        scene->display.vm->system_write = NULL;
    }
    if (scene->display.vm && scene->display.vm->skip_user==&scene->skip) {
        scene->display.vm->skip_poll=NULL;scene->display.vm->skip_cancel=NULL;
        scene->display.vm->skip_user=NULL;
    }
    memset(&scene->skip,0,sizeof(scene->skip));
}

static int system_read(void *user, unsigned index, int32_t *value) {
    MiyakoScene *scene = user;
    if (!scene || !value) return -1;
    /* Native 0x41f800 bank99/4 reads the live display mode, not a save field. */
    if (index == 4) {
        if (!scene->apply_mode) return -1;
        *value = scene->logical_mode; return 0;
    }
    if (index == 244) {
        if (!scene->bgm.bound) return -1;
        *value=scene->bgm.requested_track; return 0;
    }
    if (index==242 && scene->skip.loaded) { *value=scene->skip.state;return 0; }
    if (index==249) return miyako_voice_finished(&scene->voice,value);
    if (index==252) { *value=scene->menu.focus==-1 ? 255 : scene->menu.focus;return 0; }
    /* Read25 has a separate live source. Its zero initialization and absence
       of writes on the supported paths are independent of the write25 no-op.
       Future modal/input handlers must preserve this separate blocker. */
    if (index==25 && scene->skip.loaded) { *value=scene->skip.input_blocked;return 0; }
    return miyako_settings_get(scene->settings, index, value);
}
static int system_write(void *user, unsigned index, int32_t value) {
    MiyakoScene *scene = user;
    /*0x41fae0 has no244 setter: its unmatched index returns unchanged.
       Read244 still reports the requested BGM; never manufacture storage. */
    if (scene && index==244) return 0;
    if (scene && index==252) { scene->menu.focus=value==255 ? -1 : value;return 0; }
    if (scene && index==242 && scene->skip.loaded) { scene->skip.state=value;return 0; }
    return scene ? miyako_settings_set(scene->settings, index, value) : -1;
}
int miyako_scene_bind_skip(MiyakoScene *scene,uint32_t identity,
                           MiyakoSettingsRead read,MiyakoSettingsWrite write,void *user) {
    if (!scene || !scene->display.vm || !scene->settings || !scene->script_load ||
        scene->display.vm->skip_poll) return -120;
    int result=miyako_skip_open(&scene->skip,scene->display.vm,identity,read,write,user);
    if (result<0) return result;
    MiyakoVm *vm=scene->display.vm;
    int term=scene->current_term;
    result=miyako_skip_script(&scene->skip,term,term>=0 ? vm->flags[3][term] : 0);
    if (result) return result;
    vm->skip_poll=miyako_skip_poll;vm->skip_cancel=miyako_skip_cancel;vm->skip_user=&scene->skip;
    return 0;
}
int miyako_scene_skip_input(MiyakoScene *scene,int held,int toggle,int cancel) {
    if (!scene || !scene->skip.loaded || (held!=0 && held!=1) ||
        (toggle!=0 && toggle!=1) || (cancel!=0 && cancel!=1)) return -123;
    MiyakoVm *vm=scene->display.vm;
    scene->skip.control_held=held;
    if (cancel) { miyako_skip_cancel(&scene->skip);return 0; }
    if (!toggle) return 0;
    /* Native B cancels even outside dialogue; activation is limited to7/9. */
    if (scene->skip.state) { scene->skip.state=0;return 0; }
    if (!vm->error && !vm->timed_waiting && !vm->interaction_waiting && !vm->movie_waiting &&
        (vm->last_opcode==7 || vm->choice_waiting)) scene->skip.state=1;
    return 0;
}
int miyako_scene_bind_settings(MiyakoScene *scene, MiyakoSettings *settings) {
    if (!scene || !scene->display.vm || !settings || !settings->loaded ||
        settings->vm != scene->display.vm) return -54;
    scene->settings = settings;
    settings->vm->system_user = scene;
    settings->vm->system_read = system_read;
    settings->vm->system_write = system_write;
    return 0;
}
int miyako_scene_bind_mode(MiyakoScene *scene, MiyakoSceneMode apply, void *user) {
    if (!scene || !apply || scene->apply_mode) return -54;
    if (apply(user, 0, 0)) return -55;
    scene->apply_mode = apply; scene->mode_user = user;
    scene->logical_mode = scene->mode_hotkey_enabled = 0;
    return 0;
}
int miyako_scene_bind_bgm(MiyakoScene *scene, const MiyakoBootstrap *names,
                           const MiyakoBgmBackend *backend, void *user) {
    if (!scene || !scene->display.vm || scene->bgm.bound) return -90;
    return miyako_bgm_init(&scene->bgm,scene->display.vm,names,backend,user);
}
int miyako_scene_bind_sfx(MiyakoScene *scene, const MiyakoBootstrap *names,
                           const MiyakoSfxBackend *backend, void *user) {
    if (!scene || !scene->display.vm || scene->sfx.bound) return -93;
    return miyako_sfx_init(&scene->sfx,scene->display.vm,names,backend,user);
}
int miyako_scene_bind_movie(MiyakoScene *scene, const MiyakoMovieBackend *backend, void *user) {
    if (!scene || !scene->display.vm) return -97;
    return miyako_movie_init(&scene->movie,scene->display.vm,backend,user);
}
int miyako_scene_bind_voice(MiyakoScene *scene,const MiyakoVoiceBackend *backend,void *user) {
    if (!scene || !scene->display.vm) return -129;
    return miyako_voice_init(&scene->voice,scene->display.vm,backend,user);
}

/* The native script loader strips the optional extension for catalog lookup.
   This port only accepts a basename, avoiding filesystem traversal/aliases. */
static int script_key(char *out,const uint8_t *key,size_t length) {
    if (miyako_resource_key(out,128,key,length) || strchr(out,'/')) return -110;
    char *dot=strchr(out,'.');
    if (dot) {
        if (strcmp(dot,".mes") || dot==out) return -110;
        *dot=0;
    }
    return 0;
}
static int script_term(const MiyakoBootstrap *names,const char *key) {
    for (unsigned i=0;i<names->term_count;++i) {
        const uint8_t *source=names->terms+i*0xbc;
        size_t length=(size_t)((const uint8_t *)memchr(source,0,128)-source);
        char candidate[128];
        if (!script_key(candidate,source,length) && !strcmp(candidate,key)) return (int)i;
    }
    return -1;
}
int miyako_scene_bind_scripts(MiyakoScene *scene,const uint8_t *key,size_t length,
                              const MiyakoBootstrap *names,MiyakoSceneScriptLoad load,void *user) {
    if (!scene || !scene->display.vm || !scene->display.vm->mes.bytes || !names || !load || scene->script_load ||
        names->term_count>=1024 || (names->term_count && !names->terms)) return -110;
    char normalized[128];
    if (script_key(normalized,key,length)) return -110;
    for (unsigned i=0;i<names->term_count;++i) {
        const uint8_t *row=names->terms+i*0xbc;
        if (!memchr(row,0,128) || !memchr(row+128,0,0xbc-128)) return -110;
    }
    if (scene->display.vm->mes.size>MIYAKO_SCRIPT_MEMORY) return -112;
    scene->script_names=*names;scene->script_user=user;scene->script_load=load;
    scene->scripts[0].mes=scene->display.vm->mes;
    strcpy(scene->scripts[0].key,normalized);
    scene->scripts[0].owned=0;
    scene->script_count=1;scene->current_script=0;
    scene->script_bytes=scene->scripts[0].mes.size;
    scene->current_term=script_term(names,normalized);
    return 0;
}
static int script_switch(MiyakoScene *scene,const MiyakoInstruction *row) {
    if (!scene->script_load) return -20;
    /* Only the independently traced mode1 replacement is implemented.
       Modes with reload/resume/partial cleanup must not borrow these semantics. */
    if (scene->sakura.mode) return -128;
    if (row->arg!=1 || scene->timeline.active || scene->winset.active || scene->movie.active)
        return -110;
    char key[128];
    if (script_key(key,row->text,row->text_size)) return -110;
    if (scene->skip.loaded) {
        int result=miyako_skip_flush(&scene->skip);
        if (result) return result;
    }
    unsigned found=0;
    while (found<scene->script_count && strcmp(scene->scripts[found].key,key)) ++found;
    if (found==scene->script_count) {
        if (found==MIYAKO_SCRIPT_LIMIT) return -112;
        uint8_t *bytes=NULL;size_t size=0;
        int result=scene->script_load(scene->script_user,key,&bytes,&size);
        MiyakoMes candidate;uint32_t counts[256];
        if (result || !bytes) { free(bytes);return -111; }
        if (size>MIYAKO_SCRIPT_MEMORY-scene->script_bytes) { free(bytes);return -112; }
        if (miyako_mes_open(&candidate,bytes,size) || miyako_mes_validate(&candidate,counts)) {
            free(bytes);return -111;
        }
        scene->scripts[found].mes=candidate;strcpy(scene->scripts[found].key,key);
        scene->scripts[found].owned=1;++scene->script_count;scene->script_bytes+=size;
    }
    MiyakoVm *vm=scene->display.vm;
    int next_term=script_term(&scene->script_names,key);
    int destination_read=next_term>=0 ? vm->flags[3][next_term] : 0;
    /*0x426f70 marks outgoing BEFORE0x422d90 reads the destination mark. */
    if (next_term>=0 && next_term==scene->current_term) destination_read=1;
    /* 0x422b40 records the outgoing script in both read-marker banks.
       Catalog has1024 slots (277 populated here), NOT a256-byte limit. */
    if (scene->current_term>=0) {
        vm->flags[0][scene->current_term]=1;
        vm->flags[3][scene->current_term]=1;
    }
    /* 0x422d90(mode1)->0x41f240(-1): clear0..8/10, preserve9/11..14,
       the captured templates, origin, settings, audio and presented frame. */
    for (unsigned i=0;i<=8;++i) release_slot(scene,i);
    release_slot(scene,10);
    scene->display.counts[0]=scene->display.counts[1]=0;
    scene->window_visible=0;scene->window_mode=0;
    scene->cancel_label_size=scene->confirm_label_size=0;
    scene->cancel_label[0]=scene->confirm_label[0]=0;
    scene->sound_wait_skip_allowed=0;
    scene->checkpoint_gate=0;
    vm->mes=scene->scripts[found].mes;vm->position=2;
    vm->message_id=0;vm->name_size=vm->body_size=0;
    vm->message_count=0;vm->message_history[0]=0;
    vm->name[0]=vm->body[0]=0;
    vm->choice_count=0;vm->choice_building=vm->choice_waiting=0;
    scene->current_script=found;scene->current_term=next_term;
    if (scene->skip.loaded) miyako_skip_script(&scene->skip,next_term,destination_read);
    ++scene->script_switches;
    return 0;
}

static int checkpoint_capture(MiyakoScene *scene,const MiyakoInstruction *row) {
    MiyakoVm *vm=scene->display.vm;
    if (!scene->script_load || scene->current_script>=scene->script_count ||
        scene->scripts[scene->current_script].mes.bytes!=vm->mes.bytes ||
        vm->error || vm->timed_waiting || vm->interaction_waiting || vm->movie_waiting ||
        scene->checkpoint_captures==UINT_MAX || vm->message_count>=1000) return -136;
    MiyakoInstruction label;
    /*0x42c2d9 copies BEFORE consuming the following0x3b+string. The stored
      IP points AT that jump, so a later restore can execute it. Do not jump
      now: all278 original sites would loop back to autoload. Other paired
      record kinds are not established by this corpus and remain rejected. */
    if (miyako_mes_instruction(&vm->mes,vm->position,&label)!=1 || label.op!=0x3b)
        return -136;
    MiyakoCheckpoint *snapshot=scene->checkpoint;
    if (!snapshot) {
        snapshot=malloc(sizeof(*snapshot));
        if (!snapshot) return -81;
    }
    memset(snapshot,0,sizeof(*snapshot));
    snapshot->mes=vm->mes;
    strcpy(snapshot->script_key,scene->scripts[scene->current_script].key);
    snapshot->script_index=scene->current_script;
    snapshot->current_term=scene->current_term;
    snapshot->resume_position=vm->position;snapshot->command_position=row->position;
    snapshot->message_id=vm->message_id;
    snapshot->message_count=vm->message_count;
    memcpy(snapshot->message_history,vm->message_history,sizeof(snapshot->message_history));
    memcpy(snapshot->variables,vm->variables,sizeof(snapshot->variables));
    memcpy(snapshot->read_marks,vm->flags[0],sizeof(snapshot->read_marks));
    for (unsigned i=0;i<11;++i)
        memcpy(snapshot->image_keys[i],scene->slots[i].key,sizeof(snapshot->image_keys[i]));
    snapshot->display=scene->display;snapshot->display.vm=NULL;
    memcpy(snapshot->cancel_label,scene->cancel_label,sizeof(snapshot->cancel_label));
    memcpy(snapshot->confirm_label,scene->confirm_label,sizeof(snapshot->confirm_label));
    snapshot->cancel_label_size=scene->cancel_label_size;
    snapshot->confirm_label_size=scene->confirm_label_size;
    snapshot->window_visible=scene->window_visible;snapshot->window_mode=scene->window_mode;
    snapshot->sound_wait_skip_allowed=scene->sound_wait_skip_allowed;
    snapshot->requested_track=scene->bgm.bound ? scene->bgm.requested_track : -1;
    snapshot->requested_attenuation=scene->bgm.requested_attenuation;
    snapshot->requested_once=scene->bgm.requested_once;
    scene->checkpoint=snapshot;scene->checkpoint_gate=row->arg;
    ++scene->checkpoint_captures;
    vm->position+=label.size;
    return 0;
}

int miyako_scene_window_style(MiyakoScene *scene, int translucent, int opacity) {
    if (!scene || (translucent != 0 && translucent != 1) || opacity < 0 || opacity > 16) return -1;
    scene->translucent = translucent; scene->opacity = opacity;
    return 0;
}

static int load_image(MiyakoScene *scene, MiyakoImageSlot *old, const uint8_t *key, size_t length) {
    if (!length || (length == 1 && key[0] == '-')) { release_image(scene, old); return 0; }
    char normalized[128];
    if (miyako_resource_key(normalized, sizeof(normalized), key, length)) return -41;
    if (!scene->load) return -42;
    MiyakoImageSlot candidate;
    memset(&candidate, 0, sizeof(candidate));
    int result = scene->load(scene->load_user, normalized, &candidate.image, &candidate.metadata);
    if (result) { free(candidate.image.pixels); return -42; }
    size_t bytes = 0;
    if (!candidate.image.pixels || candidate.image.width <= 0 || candidate.image.height <= 0 ||
        candidate.image.width > 8192 || candidate.image.height > 8192 ||
        candidate.image.stride < candidate.image.width * 4 ||
        (size_t)candidate.image.stride > MIYAKO_SCENE_MEMORY / (size_t)candidate.image.height) result = -43;
    else bytes = (size_t)candidate.image.stride * candidate.image.height;
    size_t previous = old->image.pixels ? (size_t)old->image.stride * old->image.height : 0;
    if (!result && bytes > MIYAKO_SCENE_MEMORY - (scene->resident_bytes - previous)) result = -43;
    if (result) { free(candidate.image.pixels); return result; }
    strcpy(candidate.key, normalized);
    release_image(scene, old);
    *old = candidate; scene->resident_bytes += bytes;
    return 0;
}
int miyako_scene_load_slot(MiyakoScene *scene, unsigned index, const uint8_t *key, size_t length) {
    if (!scene || index >= MIYAKO_SCENE_SLOTS || !key) return -40;
    if (index==8 && scene->sakura.enabled) return -128;
    int result=load_image(scene, &scene->slots[index], key, length);
    if (!result && index==8) scene->sakura.from_slot8=0;
    return result;
}

static void sakura_stop(MiyakoScene *scene) {
    /* Native0x41bfc0 also clears cached slot8 if it supplied the live handle.
       Our independent image copy prevents a subsequent slot replacement
       from leaving an animation with a dangling handle. */
    if (scene->sakura.from_slot8) release_slot(scene,8);
    if (scene->sakura.image.pixels)
        scene->resident_bytes-=(size_t)scene->sakura.image.stride*scene->sakura.image.height;
    miyako_sakura_stop(&scene->sakura);
}
static int sakura_begin(MiyakoScene *scene,const MiyakoInstruction *row) {
    int mode=row->arg,parameter=(int)(row->values[0]>>8);
    /*0x429610/26 with unsigned255 writes only0xbc00b4, including values
       other than1. It does not change mode, resources, RNG or timer phase. */
    if (mode==255) { scene->animation_gate=(unsigned)parameter;return 0; }
    if (!scene->settings || !scene->timeline.clock_valid || scene->timeline.active ||
        scene->movie.active || scene->winset.active) return -128;
    if (!mode) { sakura_stop(scene);scene->animation_gate=0;return 0; }
    if (mode!=1 || parameter!=2) return -128;
    int32_t enabled;
    if (miyako_settings_get(scene->settings,20,&enabled)) return -128;
    MiyakoImageSlot loaded;memset(&loaded,0,sizeof(loaded));
    int from_slot8=scene->slots[8].image.pixels!=NULL;
    int result=0;
    if (enabled) {
        if (from_slot8) {
            MiyakoImageSlot *cached=&scene->slots[8];
            size_t bytes=(size_t)cached->image.stride*cached->image.height;
            if (bytes>MIYAKO_SCENE_MEMORY-scene->resident_bytes) return -43;
            loaded.image=cached->image;loaded.metadata=cached->metadata;
            loaded.image.pixels=malloc(bytes);
            if (!loaded.image.pixels) return -81;
            memcpy(loaded.image.pixels,cached->image.pixels,bytes);
        } else {
            result=load_image(scene,&loaded,(const uint8_t *)"system/sacra01",14);
            if (result) return result;
            /* Transfer separate ownership out of the scene slot accounting. */
            scene->resident_bytes-=(size_t)loaded.image.stride*loaded.image.height;
        }
    }
    size_t bytes=loaded.image.pixels ? (size_t)loaded.image.stride*loaded.image.height : 0;
    size_t old=scene->sakura.image.pixels ? (size_t)scene->sakura.image.stride*scene->sakura.image.height : 0;
    if (!result) result=miyako_sakura_begin(&scene->sakura,mode,parameter,enabled!=0,
        &loaded.image,loaded.metadata.pixel_size!=4,scene->timeline.now_ms);
    if (result) { free(loaded.image.pixels);return result; }
    scene->resident_bytes=scene->resident_bytes-old+bytes;
    scene->sakura.from_slot8=enabled && from_slot8;
    scene->animation_gate=0;
    return 0;
}

static int capture_background(MiyakoScene *scene) {
    if (scene->timeline.active || scene->movie.active || scene->winset.active ||
        scene->title.active || scene->menu.active || scene->breakup.active) return -128;
    MiyakoImageSlot *old=&scene->slots[0];
    size_t previous=old->image.pixels ? (size_t)old->image.stride*old->image.height : 0;
    if (MIYAKO_FRAME_BYTES>MIYAKO_SCENE_MEMORY-(scene->resident_bytes-previous)) return -43;
    MiyakoSurface captured={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!captured.pixels) return -81;
    /*0x404df0 copies handle0's CPU buffer. Timer0x4276c0 presents petals,
       then0x41b510 restores their rectangles via0x4252a0(0xf5). Therefore
       capture the persistent clean buffer, not scene_frame's visible layer.
       Mode9 does NOT resolve a pending composition or present a new frame. */
    int result=scene->timeline.shown.pixels ?
        miyako_timeline_frame(&scene->timeline,&captured) : 0;
    if (!scene->timeline.shown.pixels) miyako_clear(&captured,0xff000000);
    if (result) { free(captured.pixels);return result; }
    for (size_t i=3;i<MIYAKO_FRAME_BYTES;i+=4) captured.pixels[i]=255;
    release_slot(scene,0);
    old->image=captured;old->metadata.pixel_size=4;
    scene->resident_bytes+=MIYAKO_FRAME_BYTES;
    for (unsigned i=1;i<=5;++i) release_slot(scene,i);
    scene->display.counts[0]=scene->display.counts[1]=0;
    scene->display.origin_x=scene->display.origin_y=0;
    return 0;
}

static int breakup_begin(MiyakoScene *scene,const MiyakoInstruction *row) {
    if (row->values[0]>>8!=4 || scene->breakup.active || scene->timeline.active ||
        scene->movie.active || scene->winset.active || scene->title.active ||
        scene->menu.active || scene->sakura.enabled || !scene->settings ||
        !scene->timeline.clock_valid || scene->timeline.now_ms>UINT64_MAX-40) return -134;
    MiyakoImageSlot mask;memset(&mask,0,sizeof(mask));
    int result=load_image(scene,&mask,(const uint8_t *)"system/eff",10);
    if (result) return result;
    if (mask.metadata.pixel_size!=3 || mask.image.width!=800 || mask.image.height!=32 ||
        MIYAKO_FRAME_BYTES>MIYAKO_SCENE_MEMORY-scene->resident_bytes) {
        release_image(scene,&mask);return -134;
    }
    MiyakoSurface capture={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!capture.pixels) { release_image(scene,&mask);return -81; }
    int pending=scene->display.pending_composition;
    /* Dispatcher resolves pending layout before scrbrk capture. Clean screen
       storage excludes the transient particle layer, as in mode9. */
    result=pending ? miyako_scene_compose(scene,&capture,-1) :
        (scene->timeline.shown.pixels ? miyako_timeline_frame(&scene->timeline,&capture) : 0);
    if (!pending && !scene->timeline.shown.pixels) miyako_clear(&capture,0xff000000);
    if (!result) for (size_t i=3;i<MIYAKO_FRAME_BYTES;i+=4) capture.pixels[i]=255;
    if (!result) result=miyako_timeline_present(&scene->timeline,&capture);
    if (!result) result=miyako_breakup_begin(&scene->breakup,4,&capture,&mask.image,scene->timeline.now_ms);
    if (result) {
        scene->display.pending_composition=pending;
        free(capture.pixels);release_image(scene,&mask);return result;
    }
    scene->resident_bytes+=MIYAKO_FRAME_BYTES;
    scene->breakup.command_position=row->position;
    scene->animation_gate=1;
    result=miyako_breakup_tick(&scene->breakup,&scene->timeline.shown,scene->timeline.now_ms);
    if (result<0) return result;
    scene->present_pending=1;scene->window_visible=0;++scene->presents;
    scene->display.vm->timed_waiting=1;
    return MIYAKO_VM_TIMED;
}

static int presentation(MiyakoScene *scene, const MiyakoInstruction *row) {
    /* Native mode9 ignores its second byte and performs no speed lookup. */
    if (row->arg==9) return capture_background(scene);
    if (row->arg==14) {
        int32_t enabled;
        if (!scene->settings || miyako_settings_get(scene->settings,20,&enabled)) return -134;
        if (enabled) return breakup_begin(scene,row);
        /* Disabled native animation falls back to mode2 through state0x0d.
           Its speed is the ordinary setting, not mode14's parameter. */
        MiyakoInstruction fallback=*row;fallback.arg=2;fallback.values[0]=2;
        return presentation(scene,&fallback);
    }
    /* Animated transition/foreground composition is still a separate consumer. */
    if (scene->sakura.enabled) return -128;
    unsigned mode = row->arg, parameter = row->values[0] >> 8;
    if (mode != 0 && mode != 2 && mode != 5 && (mode < 20 || mode > 22)) return -20;
    if ((mode == 0 || mode == 2 || mode == 5) && parameter) return -20;
    int32_t speed = 0;
    if (mode != 5 && !parameter &&
        miyako_vm_get(scene->display.vm,99,12,&speed)) return -53;
    if (mode == 2) {
        if (scene->timeline.active || scene->winset.active) return -80;
        /* 0x41f240(0) clears the background and both display-list counts;
           0x404df0 then captures the current screen into that background slot.
           Keep the capture after the fade, as the native handle remains live.
           Prepare all fallible work before replacing the previous slot. */
        MiyakoImageSlot *old=&scene->slots[0];
        size_t previous=old->image.pixels ? (size_t)old->image.stride*old->image.height : 0;
        if (MIYAKO_FRAME_BYTES > MIYAKO_SCENE_MEMORY-(scene->resident_bytes-previous)) return -43;
        MiyakoSurface captured={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
        if (!captured.pixels) return -81;
        /* Dispatcher0x429610 first resolves0x900b78, rebuilding the screen
           before the capture when a composition is pending. In START the
           win_back load leaves that flag set, even after window interaction. */
        int pending=scene->display.pending_composition;
        int result=pending ? miyako_scene_compose(scene,&captured,-1) : miyako_scene_frame(scene,&captured);
        /* Native screen storage is24-bit; captured backgrounds have no alpha. */
        if (!result) for (size_t i=3;i<MIYAKO_FRAME_BYTES;i+=4) captured.pixels[i]=255;
        if (!result) result=miyako_timeline_fadeout(&scene->timeline,&captured,speed);
        if (result) {
            scene->display.pending_composition=pending;
            free(captured.pixels); return result;
        }
        release_slot(scene,0);
        old->image=captured; old->metadata.pixel_size=4;
        scene->resident_bytes+=MIYAKO_FRAME_BYTES;
        scene->display.counts[0]=scene->display.counts[1]=0;
        scene->display.pending_composition=0;
        scene->present_pending=1;scene->window_visible=0;++scene->presents;
        scene->display.vm->timed_waiting=1;
        return MIYAKO_VM_TIMED;
    }
    MiyakoSurface composed = {malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!composed.pixels) return -81;
    int result = miyako_scene_compose(scene,&composed,-1);
    if (!result) {
        if (mode == 5) result=miyako_timeline_present(&scene->timeline,&composed);
        else if (mode == 0) result=miyako_timeline_accumulate(&scene->timeline,&composed,speed);
        else result=miyako_timeline_fade(&scene->timeline,&composed,mode,parameter,speed);
    }
    free(composed.pixels);
    if (result) return result;
    scene->present_pending=1; scene->window_visible=0; ++scene->presents;
    if (mode == 5) return MIYAKO_VM_PRESENT;
    scene->display.vm->timed_waiting=1;
    return MIYAKO_VM_TIMED;
}

static int winset_part(MiyakoScene *scene,MiyakoSurface *dst,int image,
                        int x,int y,int right,int bottom,int source_x,int source_y) {
    MiyakoImageSlot *slot=&scene->slots[6+image];
    if (!slot->image.pixels) return -95;
    return miyako_scene_blit(dst,&slot->image,x-source_x,y-source_y,x,y,
                            right-x,bottom-y,16,slot->metadata.pixel_size!=4);
}
static int winset_buttons(MiyakoScene *scene,MiyakoSurface *dst,int initial) {
    for (int i=0;i<4;++i) {
        const MiyakoWinsetButton *b=&miyako_winset_buttons[i];
        int state=initial ? 0 : scene->winset.state[i];
        int frame=state ? state-1 : 0;
        int result=winset_part(scene,dst,b->image,b->x,b->y,b->right,b->bottom,
                               b->source_x[frame],b->source_y[frame]);
        if (result) return result;
    }
    return 0;
}
static int winset_begin(MiyakoScene *scene) {
    if (scene->winset.active || !scene->sfx.bound || scene->timeline.active ||
        !scene->timeline.clock_valid || scene->timeline.now_ms>UINT64_MAX-33) return -95;
    MiyakoImageSlot *base=&scene->slots[0];
    if (!base->image.pixels || base->image.width!=1024 || base->image.height!=576 ||
        base->image.stride!=4096) return -95;
    for (unsigned i=6;i<=8;++i) if (!scene->slots[i].image.pixels) return -95;
    int result=load_image(scene,&scene->winset_back,(const uint8_t *)"system/win_back2",16);
    if (result) return result;
    MiyakoSurface candidate={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!candidate.pixels) { release_image(scene,&scene->winset_back);return -81; }
    memcpy(candidate.pixels,base->image.pixels,MIYAKO_FRAME_BYTES);
    /* Three result fields are-1 at init: omit parts3/4/5. The original
       mutates only the background with these parts, then draws buttons on
       the separate screen. Preserve that ownership for later restoration. */
    for (unsigned i=0;i<3 && !result;++i) {
        const MiyakoWinsetPart *p=&miyako_winset_parts[i];
        result=winset_part(scene,&candidate,p->image,p->x,p->y,p->right,p->bottom,p->source_x,p->source_y);
    }
    MiyakoSurface shown={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!shown.pixels) result=-81;
    if (!result) {
        memcpy(shown.pixels,candidate.pixels,MIYAKO_FRAME_BYTES);
        result=winset_buttons(scene,&shown,1);
    }
    if (!result) result=miyako_timeline_present(&scene->timeline,&shown);
    free(shown.pixels);
    if (result) { free(candidate.pixels);release_image(scene,&scene->winset_back);return result; }
    free(base->image.pixels);base->image=candidate; /*Same exact resident size.*/
    miyako_winset_begin(&scene->winset,scene->timeline.now_ms);
    scene->display.vm->interaction_waiting=1;
    scene->present_pending=1;++scene->presents;
    return MIYAKO_VM_INTERACTION;
}
static int winset_tick(MiyakoScene *scene,uint64_t now_ms) {
    int result=miyako_winset_tick(&scene->winset,scene->display.vm,&scene->sfx,now_ms);
    if (result<0) return result;
    if (!result) return 0;
    MiyakoSurface candidate={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!candidate.pixels) return -81;
    int drawn=miyako_timeline_frame(&scene->timeline,&candidate);
    for (int i=0;i<4 && !drawn;++i) {
        if (!scene->winset.restore[i]) continue;
        const MiyakoWinsetButton *b=&miyako_winset_buttons[i];
        drawn=miyako_scene_blit(&candidate,&scene->slots[0].image,0,0,b->x,b->y,
            b->right-b->x,b->bottom-b->y,16,0);
    }
    if (!drawn) {
        const MiyakoWinsetButton *b=&miyako_winset_buttons[scene->winset.selected_draw];
        drawn=winset_part(scene,&candidate,b->image,b->x,b->y,b->right,b->bottom,
                          b->source_x[2],b->source_y[2]);
    }
    for (int i=0;i<4 && !drawn;++i) {
        int frame=scene->winset.draw[i]-1;
        if (frame<0) continue;
        const MiyakoWinsetButton *b=&miyako_winset_buttons[i];
        drawn=winset_part(scene,&candidate,b->image,b->x,b->y,b->right,b->bottom,
                          b->source_x[frame],b->source_y[frame]);
    }
    if (!drawn) drawn=miyako_timeline_present(&scene->timeline,&candidate);
    free(candidate.pixels);
    if (drawn) return drawn;
    scene->present_pending=1;++scene->presents;
    if (result==1) { release_image(scene,&scene->winset_back);return 1; }
    return 0;
}

static int title_begin(MiyakoScene *scene,const MiyakoInstruction *row) {
    if (scene->title.active || scene->timeline.active || scene->winset.active ||
        scene->movie.active || !scene->timeline.clock_valid ||
        scene->display.pending_composition || scene->display.origin_x || scene->display.origin_y ||
        scene->display.counts[0] || scene->display.counts[1]) return -132;
    MiyakoImageSlot *base=&scene->slots[0],*sheet=&scene->slots[6];
    /*0x40f010 is an opaque24-bit background copy. Validate this consumer's
       actual resource geometry before changing state or the shown frame. */
    if (!base->image.pixels || base->image.width!=1024 || base->image.height!=576 ||
        base->image.stride!=4096 || base->metadata.pixel_size!=3 ||
        !sheet->image.pixels || sheet->image.width<400 || sheet->image.height<200) return -132;
    MiyakoTitle candidate={0};
    uint64_t origin=scene->winset.origin_ms,next=scene->winset.next_ms;
    if (scene->title.updates && scene->title.last_ms>=scene->winset.last_ms) {
        origin=scene->title.origin_ms;next=scene->title.next_ms;
    }
    int result=miyako_title_begin(&candidate,row->values[0]>>8,scene->timeline.now_ms,
                                  origin,next);
    if (result) return result;
    result=miyako_timeline_present(&scene->timeline,&base->image);
    if (result) return result;
    candidate.command_position=row->position;
    scene->title=candidate;
    scene->display.vm->interaction_waiting=1;
    scene->present_pending=1;++scene->presents;
    return MIYAKO_VM_INTERACTION;
}
static int title_tick(MiyakoScene *scene,uint64_t now_ms) {
    MiyakoTitle candidate=scene->title;
    int result=miyako_title_tick(&candidate,now_ms);
    if (result<=0) {
        if (!result) scene->title=candidate;
        return result;
    }
    MiyakoSurface *shown=&scene->timeline.shown;
    if (!shown->pixels) return -132;
    /* Keep the clean persistent screen separate from the particle layer.
       Restore ALL old rectangles before drawing ANY newly moved strip. */
    for (unsigned i=0;i<5;++i) {
        const MiyakoTitlePart *p=&miyako_title_parts[i];
        int drawn=miyako_scene_blit(shown,&scene->slots[0].image,0,0,
            candidate.old_x[i],candidate.old_y[i],p->width,p->height,16,0);
        if (drawn) return drawn;
    }
    MiyakoImageSlot *sheet=&scene->slots[6];
    for (unsigned i=0;i<5;++i) {
        const MiyakoTitlePart *p=&miyako_title_parts[i];
        int drawn=miyako_scene_blit(shown,&sheet->image,candidate.x[i]-p->source_x,
            candidate.y[i]-p->source_y,candidate.x[i],candidate.y[i],p->width,p->height,
            16,sheet->metadata.pixel_size!=4);
        if (drawn) return drawn;
    }
    scene->title=candidate;
    scene->present_pending=1;++scene->presents;
    if (result==1) scene->display.vm->interaction_waiting=0;
    return result==1;
}

static int menu_draw(MiyakoScene *scene) {
    MiyakoSurface candidate={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
    if (!candidate.pixels) return -81;
    int result=miyako_scene_blit(&candidate,&scene->slots[0].image,0,0,0,0,1024,576,16,0);
    for (unsigned i=0;i<scene->ui.count && !result;++i) {
        const MiyakoButton *button=&scene->ui.buttons[i];
        unsigned state=scene->menu.focus==(int)i ? (scene->menu.pressed ? 2u : 1u) : 0u;
        const MiyakoButtonPart *p=&button->parts[state];
        MiyakoImageSlot *image=&scene->slots[p->style];
        result=miyako_scene_blit(&candidate,&image->image,p->origin_x,p->origin_y,
                                p->x,p->y,p->width,p->height,16,image->metadata.pixel_size!=4);
    }
    if (!result) result=miyako_timeline_present(&scene->timeline,&candidate);
    free(candidate.pixels);
    if (!result) { scene->display.pending_composition=0;scene->present_pending=1;++scene->presents; }
    return result;
}
static int menu_begin(MiyakoScene *scene,const MiyakoInstruction *row) {
    if (scene->timeline.active || scene->winset.active || scene->title.active || scene->movie.active ||
        scene->display.origin_x || scene->display.origin_y || scene->display.counts[0] ||
        scene->display.counts[1] || !scene->sfx.bound ||
        scene->menu.last_ms!=scene->timeline.now_ms) return -133;
    const MiyakoImageSlot *base=&scene->slots[0];
    if (!base->image.pixels || base->image.width!=1024 || base->image.height!=576 ||
        base->image.stride!=4096 || base->metadata.pixel_size!=3) return -133;
    MiyakoMenu old=scene->menu;
    int result=miyako_menu_begin(&scene->menu,&scene->ui,row->arg,row->values[0]>>8,row->position);
    if (result) return result;
    for (unsigned i=0;i<scene->ui.count;++i) {
        const MiyakoButton *b=&scene->ui.buttons[i];
        if ((b->hover_sound!=255 && (b->hover_sound<0 || (unsigned)b->hover_sound>=scene->sfx.count)) ||
            (b->confirm_sound!=255 && (b->confirm_sound<0 || (unsigned)b->confirm_sound>=scene->sfx.count))) result=-133;
        for (unsigned j=0;j<b->part_count;++j) {
            const MiyakoButtonPart *p=&b->parts[j];
            const MiyakoImageSlot *image=&scene->slots[p->style];
            if (!image->image.pixels || (image->metadata.pixel_size!=1 &&
                image->metadata.pixel_size!=3 && image->metadata.pixel_size!=4)) result=-133;
        }
    }
    if (!result) result=menu_draw(scene);
    if (result) { scene->menu=old;return result; }
    scene->display.vm->interaction_waiting=1;
    return MIYAKO_VM_INTERACTION;
}
static int menu_error(MiyakoScene *scene,int error) {
    scene->display.vm->error=error;
    scene->display.vm->error_position=scene->menu.command_position;
    scene->display.vm->error_opcode=0x0a;
    return error;
}
static int menu_sound(MiyakoScene *scene,int index,int confirm) {
    if (index<0 || (unsigned)index>=scene->ui.count) return 0;
    const MiyakoButton *b=&scene->ui.buttons[index];
    int sound=confirm ? b->confirm_sound : b->hover_sound;
    return sound==255 ? 0 : miyako_sfx_play(&scene->sfx,(unsigned)sound);
}
static int menu_confirm(MiyakoScene *scene,int index) {
    if (index<0 || (unsigned)index>=scene->ui.count) return 0;
    int sound=menu_sound(scene,index,1);
    if (sound) return menu_error(scene,sound);
    const char *label=scene->ui.buttons[index].label;
    if (miyako_vm_jump(scene->display.vm,(const uint8_t *)label,strlen(label))) return 0;
    scene->menu.active=0;scene->display.vm->interaction_waiting=0;
    return 1;
}
int miyako_scene_menu_key(MiyakoScene *scene,unsigned key) {
    if (!scene || !scene->display.vm) return -133;
    if (!scene->menu.active || scene->display.vm->error ||
        (scene->skip.loaded && scene->skip.input_blocked)) return 0;
    if (key==0x1b) {
        if (scene->cancel_label_size &&
            !miyako_vm_jump(scene->display.vm,scene->cancel_label,scene->cancel_label_size)) {
            scene->cancel_label_size=0;scene->cancel_label[0]=0;
            scene->menu.active=0;scene->display.vm->interaction_waiting=0;return 1;
        }
        return 0;
    }
    if (key==0x0d) return menu_confirm(scene,scene->menu.focus);
    if (key<0x25 || key>0x28) return 0;
    int result=miyako_menu_navigate(&scene->menu,&scene->ui,(key==0x25 || key==0x26) ? -1 : 1);
    if (result<0) return menu_error(scene,result);
    if (result) {
        result=menu_sound(scene,scene->menu.focus,0);
        if (!result) result=menu_draw(scene);
        if (result) return menu_error(scene,result);
    }
    return 0;
}
int miyako_scene_menu_pointer(MiyakoScene *scene,int x,int y,int held,int release) {
    if (!scene || !scene->display.vm || (release!=0 && release!=1) ||
        (held!=0 && held!=1) || (held && release)) return -133;
    if (!scene->menu.active || scene->display.vm->error ||
        (scene->skip.loaded && scene->skip.input_blocked)) return 0;
    /* Native WM_LBUTTONUP dispatches hit/confirm directly. It does not run
       hover painting again, so the last pressed image remains until replaced. */
    if (release) return menu_confirm(scene,miyako_menu_hit(&scene->ui,x,y));
    int previous=scene->menu.focus;
    int result=miyako_menu_pointer(&scene->menu,&scene->ui,x,y,held);
    if (result<0) return menu_error(scene,result);
    if (result) {
        if (previous!=scene->menu.focus) result=menu_sound(scene,scene->menu.focus,0);
        else result=0;
        if (!result) result=menu_draw(scene);
        if (result) return menu_error(scene,result);
    }
    return 0;
}

static int sound_wait_begin(MiyakoScene *scene,const MiyakoInstruction *row) {
    MiyakoVm *vm=scene->display.vm;
    if (scene->sound_wait.active || scene->timeline.active || vm->timed_waiting ||
        vm->interaction_waiting || vm->movie_waiting || !scene->timeline.clock_valid ||
        scene->timeline.now_ms>UINT64_MAX-100) return -135;
    /*0x429610 combines the first operand of adjacent0x13 records. The first
      record's second signed byte is the initial poll counter; later second
      operands are NOT copied. Deadline capture0/mask8 need stream duration. */
    int mask=(int8_t)row->arg;
    if (!mask || (mask & ~7)) return -135;
    size_t after=vm->position;
    while (after<vm->mes.code_size) {
        MiyakoInstruction next;
        int parsed=miyako_mes_instruction(&vm->mes,after,&next);
        if (parsed<0) return -135;
        if (!parsed || next.op!=0x13) break;
        mask|=(int8_t)next.arg;
        if (mask & ~7) return -135;
        after+=next.size;
    }
    if (((mask&1) && !scene->bgm.bound) || ((mask&2) && !scene->voice.bound) ||
        ((mask&4) && !scene->sfx.bound)) return -135;
    MiyakoSoundWait candidate={0};
    candidate.active=1;candidate.mask=mask;candidate.polls=(int8_t)(row->values[0]>>8);
    candidate.next_ms=candidate.last_ms=scene->timeline.now_ms;
    candidate.command_position=row->position;
    scene->sound_wait=candidate;vm->position=after;vm->timed_waiting=1;
    return MIYAKO_VM_TIMED;
}
static int sound_wait_tick(MiyakoScene *scene,uint64_t now_ms) {
    MiyakoSoundWait *wait=&scene->sound_wait;
    MiyakoVm *vm=scene->display.vm;
    if (now_ms<wait->last_ms || now_ms>UINT64_MAX-100) return -135;
    wait->last_ms=now_ms;
    if (now_ms<wait->next_ms) return 0;
    /* Handler0x4272ac runs immediately after dispatch, then at100ms.
       Windows timer delivery collapses a late callback to ONE poll. */
    wait->next_ms=now_ms+100;
    if (wait->polls<3) ++wait->polls;
    int32_t finished;
    int result;
    if (wait->mask&1) {
        result=miyako_bgm_finished(&scene->bgm,&finished);
        if (result) return result;
        if (!finished) return 0; /*Music cannot be bypassed by skip.*/
    }
    if (wait->mask&2) {
        result=miyako_voice_finished(&scene->voice,&finished);
        if (result) return result;
        if (!finished) {
            int skip=scene->sound_wait_skip_allowed && vm->skip_poll ? vm->skip_poll(vm->skip_user) : 0;
            if (skip<0) return skip;
            if (!skip || wait->polls<3) return 0;
            result=miyako_voice_stop(&scene->voice);
            if (result) return result;
            /*Native voice cancellation stops selected SE unconditionally.*/
            if ((wait->mask&4) && (result=miyako_sfx_stop(&scene->sfx))) return result;
            goto complete;
        }
    }
    if (wait->mask&4) {
        result=miyako_sfx_finished(&scene->sfx,&finished);
        if (result) return result;
        if (!finished) {
            int skip=scene->sound_wait_skip_allowed && vm->skip_poll ? vm->skip_poll(vm->skip_user) : 0;
            if (skip<0) return skip;
            if (!skip || wait->polls<3) return 0;
            result=miyako_sfx_stop(&scene->sfx);
            if (result) return result;
        }
    }
complete:
    wait->active=0;vm->timed_waiting=0;return 1;
}
static int sound_wait_error(MiyakoScene *scene,int result) {
    if (result<0 && scene->sound_wait.active) {
        scene->display.vm->error=result;
        scene->display.vm->error_position=scene->sound_wait.command_position;
        scene->display.vm->error_opcode=0x13;
    }
    return result;
}

int miyako_scene_wait_input(MiyakoScene *scene,int confirm,int cancel) {
    if (!scene || !scene->display.vm || (confirm!=0 && confirm!=1) ||
        (cancel!=0 && cancel!=1)) return -131;
    MiyakoVm *vm=scene->display.vm;
    if (vm->error || !vm->timed_waiting || !scene->timeline.active ||
        scene->timeline.mode!=0x12 || (scene->skip.loaded && scene->skip.input_blocked)) return 0;
    uint8_t *label=cancel ? scene->cancel_label : scene->confirm_label;
    size_t *size=cancel ? &scene->cancel_label_size : &scene->confirm_label_size;
    if ((confirm || cancel) && *size && !miyako_vm_jump(vm,label,*size)) {
        label[0]=0;*size=0;scene->timeline.active=0;vm->timed_waiting=0;return 1;
    }
    return 0;
}

int miyako_scene_tick(MiyakoScene *scene, uint64_t now_ms, int confirm) {
    if (!scene || !scene->display.vm) return -40;
    if (confirm!=0 && confirm!=1) return -82;
    if (scene->sound_wait.active) {
        if (scene->display.vm->error) return scene->display.vm->error;
        if (now_ms<scene->sound_wait.last_ms || now_ms>UINT64_MAX-100)
            return sound_wait_error(scene,-135);
    }
    int periodic=miyako_menu_clock(&scene->menu,now_ms);
    if (periodic<0 && scene->menu.active) return menu_error(scene,periodic);
    if (scene->bgm.bound) {
        int audio=miyako_bgm_tick(&scene->bgm,now_ms);
        if (audio) return scene->menu.active ? menu_error(scene,audio) : sound_wait_error(scene,audio);
    }
    int sound=miyako_sfx_tick(&scene->sfx);
    if (sound) return scene->menu.active ? menu_error(scene,sound) : sound_wait_error(scene,sound);
    sound=miyako_voice_tick(&scene->voice);
    if (sound) return scene->menu.active ? menu_error(scene,sound) : sound_wait_error(scene,sound);
    if (scene->breakup.active) {
        int clock=miyako_timeline_tick(&scene->timeline,now_ms,0);
        unsigned updates=scene->breakup.updates;
        int result=clock<0 ? clock : miyako_breakup_tick(&scene->breakup,&scene->timeline.shown,now_ms);
        if (result<0) {
            scene->display.vm->error=result;
            scene->display.vm->error_position=scene->breakup.command_position;
            scene->display.vm->error_opcode=0x0d;return result;
        }
        if (updates!=scene->breakup.updates) { scene->present_pending=1;++scene->presents; }
        if (result>0) {
            scene->resident_bytes-=(size_t)scene->breakup.screen.stride*scene->breakup.screen.height;
            scene->resident_bytes-=(size_t)scene->breakup.mask.stride*scene->breakup.mask.height;
            miyako_breakup_free(&scene->breakup);
            for (unsigned i=1;i<=5;++i) release_slot(scene,i);
            scene->display.counts[0]=0;scene->display.pending_composition=0;
            scene->animation_gate=0;scene->display.vm->timed_waiting=0;
        }
        return result;
    }
    if (scene->movie.active) {
        int clock=miyako_timeline_tick(&scene->timeline,now_ms,0);
        int result=clock<0 ? clock : miyako_movie_tick(&scene->movie,now_ms);
        if (result<0) {
            scene->display.vm->error=result;
            scene->display.vm->error_position=scene->movie.command_position;
            scene->display.vm->error_opcode=0x39;
        }
        return result;
    }
    if (scene->winset.active) {
        int clock=miyako_timeline_tick(&scene->timeline,now_ms,0);
        int result=clock<0 ? clock : winset_tick(scene,now_ms);
        if (result<0) {
            scene->display.vm->error=result;
            scene->display.vm->error_position=scene->winset.command_position;
            scene->display.vm->error_opcode=0x1c;
        }
        return result;
    }
    if (scene->title.active) {
        int clock=miyako_timeline_tick(&scene->timeline,now_ms,0);
        int result=clock<0 ? clock : title_tick(scene,now_ms);
        if (result<0) {
            scene->display.vm->error=result;
            scene->display.vm->error_position=scene->title.command_position;
            scene->display.vm->error_opcode=0x1c;
            return result;
        }
        if (scene->sakura.mode) {
            int32_t enabled;
            if (miyako_settings_get(scene->settings,20,&enabled) ||
                (enabled!=0)!=scene->sakura.enabled) return -128;
            int advanced=miyako_sakura_tick(&scene->sakura,now_ms,scene->animation_gate!=0);
            if (advanced<0) return advanced;
            if (advanced>0) { scene->present_pending=1;++scene->presents; }
        }
        return result;
    }
    if ((confirm!=0 && confirm!=1) || (scene->timeline.clock_valid && now_ms<scene->timeline.now_ms)) return -82;
    int input=miyako_scene_wait_input(scene,confirm,0);
    if (input<0) return input;
    int blocked=scene->skip.loaded && scene->skip.input_blocked;
    int result = miyako_timeline_tick(&scene->timeline,now_ms,(input || blocked) ? 0 : confirm);
    if (result<0) return result;
    if (scene->sakura.mode) {
        int32_t enabled;
        if (miyako_settings_get(scene->settings,20,&enabled) ||
            (enabled!=0)!=scene->sakura.enabled) return -128;
        int advanced=miyako_sakura_tick(&scene->sakura,now_ms,
            scene->animation_gate!=0 || scene->display.pending_composition!=0);
        if (advanced<0) return advanced;
        if (advanced>0) { scene->present_pending=1;++scene->presents; }
    }
    if (result > 0) scene->display.vm->timed_waiting=0;
    if (scene->sound_wait.active) {
        return sound_wait_error(scene,sound_wait_tick(scene,now_ms));
    }
    if (scene->menu.active) {
        int completed=miyako_menu_tick(&scene->menu,periodic);
        if (completed<0) return menu_error(scene,completed);
        if (completed) { scene->display.vm->interaction_waiting=0;return 1; }
    }
    return input ? 1 : result;
}
int miyako_scene_frame(MiyakoScene *scene, MiyakoSurface *dst) {
    if (!scene || !dst) return -40;
    if (scene->movie.active) return scene->movie.backend.frame(scene->movie.user,dst);
    if (scene->timeline.shown.pixels) {
        int result=miyako_timeline_frame(&scene->timeline,dst);
        if (!result && !scene->display.pending_composition) result=miyako_sakura_draw(&scene->sakura,dst);
        return result;
    }
    /* Before the first presentation the native screen starts black. */
    if (!dst->pixels || dst->width!=1024 || dst->height!=576 || dst->stride<4096) return -80;
    miyako_clear(dst,0xff000000); return 0;
}

int miyako_scene_event(void *user, const MiyakoInstruction *row) {
    MiyakoScene *scene = user;
    if (!scene || !row || !scene->display.vm) return -40;
    /* Skip acceleration for effects/voice is not yet ported. Never pretend
       their ordinary timing is the native skip behavior. Zero-state startup
       continues, while an actual skip request at these consumers stops. */
    if (scene->skip.loaded && (scene->skip.state || scene->skip.control_held) &&
        (row->op==0x0d || row->op==0x12 || row->op==0x37 || row->op==0x39)) return -127;
    switch (row->op) {
    case 0x1a:
        return checkpoint_capture(scene,row);
    case 0x0a:
        return menu_begin(scene,row);
    case 0x3c: case 0x3d: {
        if (row->text_size>=32 || (row->text_size && (!row->text || memchr(row->text,0,row->text_size)))) return -131;
        uint8_t *label=row->op==0x3c ? scene->cancel_label : scene->confirm_label;
        size_t *size=row->op==0x3c ? &scene->cancel_label_size : &scene->confirm_label_size;
        if (row->text_size) memcpy(label,row->text,row->text_size);
        label[row->text_size]=0;*size=row->text_size;return 0;
    }
    case 0x37:
        if (!scene->voice.bound) return -20;
        /* The layout-before-voice accumulation consumer remains separate. */
        if (scene->display.pending_composition && !(row->text_size==1 && row->text[0]=='-') &&
            !(row->text_size==2 && !memcmp(row->text,"--",2))) return -129;
        return miyako_voice_command(&scene->voice,row);
    case 0x26:
        return sakura_begin(scene,row);
    case 0x2e:
        return script_switch(scene,row);
    case 0x39: {
        /* Native0x426f70 stops the old BGM before entering its blocking movie
           loop. Absence of a movie backend remains the historical hard stop. */
        if (!scene->movie.bound) return -20;
        if (scene->timeline.active || scene->winset.active) return -97;
        if (scene->bgm.bound && miyako_bgm_stop(&scene->bgm)) return -91;
        return miyako_movie_begin(&scene->movie,row);
    }
    case 0x05: case 0x11:
        return scene->bgm.bound ? miyako_bgm_command(&scene->bgm,row) : -20;
    case 0x13:
        return sound_wait_begin(scene,row);
    case 0x12: {
        unsigned flags=row->values[0]>>8;
        if (flags>1 || scene->timeline.active ||
            UINT64_MAX-scene->timeline.now_ms<row->arg*200u) return -80;
        /*0x429610 wait ->0x423570/0x423050/0x4203e0.
          Commit clean layout before waiting; particles stay a separate layer.*/
        if (scene->display.pending_composition) {
            if (scene->display.origin_x || scene->display.origin_y) return -129;
            MiyakoSurface frame={malloc(MIYAKO_FRAME_BYTES),1024,576,4096};
            if (!frame.pixels) return -81;
            int composed=miyako_scene_compose(scene,&frame,-1);
            if (!composed) composed=miyako_timeline_present(&scene->timeline,&frame);
            free(frame.pixels);
            if (composed) { scene->display.pending_composition=1;return composed; }
            scene->present_pending=1;++scene->presents;
        }
        int result = miyako_timeline_wait(&scene->timeline,row->arg,row->values[0] >> 8);
        if (result) return result;
        scene->display.vm->timed_waiting=1;
        return MIYAKO_VM_TIMED;
    }
    case 0x1c: {
        MiyakoVm *vm = scene->display.vm;
        int32_t value;
        /* Only these actual native consumers are implemented. */
        if (!scene->settings || (row->values[0] >> 8)) return -20;
        switch (row->arg) {
        case 210:
            return title_begin(scene,row);
        case 216: {
            int result=winset_begin(scene);
            if (result==MIYAKO_VM_INTERACTION) scene->winset.command_position=row->position;
            return result;
        }
        case 217: /* 0x40ab80/0xd9 -> bank99/11 = 15-bank100/22. */
            if (miyako_vm_get(vm, 100, 22, &value) || miyako_vm_set(vm, 99, 11, 15 - value)) return -53;
            return 0;
        case 218: /* 0x421e70 only restores text speed if the temporary flag is1. */
            if (miyako_vm_get(vm, 100, 16, &value)) return -53;
            if (value != 1) return 0;
            if (miyako_vm_set(vm, 100, 16, 0) || miyako_vm_get(vm, 100, 51, &value) ||
                miyako_vm_set(vm, 99, 13, value)) return -53;
            return 0;
        case 211:
            return load_image(scene, &scene->backlog, (const uint8_t *)"system/bklog", 12);
        default: return -20;
        }
    }
    case 0x16: {
        unsigned parameter = row->values[0] >> 8;
        if (row->arg==13) {
            scene->sound_wait_skip_allowed=(int8_t)parameter;return 0;
        }
        if (row->arg == 5 && !parameter && scene->settings) {
            int saved=scene->skip.loaded ? miyako_skip_flush(&scene->skip) : 0;
            return saved ? saved : miyako_settings_flush(scene->settings);
        }
        /* 0x16/7 writes 0x8c4034, read only by the PC Alt+Enter handler.
           0x16/8 requests 0x40d300. Preserve their script-visible state while
           the Vita backend retains the fixed 1024x576 -> 960x540 viewport. */
        if ((row->arg != 7 && row->arg != 8) || parameter > 1) return -20;
        if (!scene->apply_mode || scene->timeline.active) return -55;
        int mode = row->arg == 8 ? (int)parameter : scene->logical_mode;
        int hotkey = row->arg == 7 ? (int)parameter : scene->mode_hotkey_enabled;
        if (scene->apply_mode(scene->mode_user, mode, hotkey)) return -55;
        scene->logical_mode = mode; scene->mode_hotkey_enabled = hotkey;
        return 0;
    }
    case 0x2a:
        if (row->arg > 3) return -44;
        return miyako_scene_load_slot(scene, 11 + row->arg, row->text, row->text_size);
    case 0x30: {
        /* '*' table substitutions and '--' restoration need saved scene state. */
        if (row->text_size && (row->text[0] == '*' ||
            (row->text_size == 2 && !memcmp(row->text, "--", 2)))) return -44;
        int result = miyako_scene_load_slot(scene, 0, row->text, row->text_size);
        if (result) return result;
        for (unsigned i = 1; i <= 4; ++i) release_slot(scene, i);
        scene->display.counts[0] = scene->display.counts[1] = 0;
        scene->display.origin_x = scene->display.origin_y = 0;
        scene->display.pending_composition = 1;
        scene->window_visible = 0;
        return 0;
    }
    case 0x31: case 0x32: case 0x33:
        return miyako_scene_load_slot(scene, row->op - 0x31 + 6, row->text, row->text_size);
    case 0x4a:
        if (row->text_size >= sizeof(scene->version) - scene->version_size) return -45;
        memcpy(scene->version + scene->version_size, row->text, row->text_size);
        scene->version_size += row->text_size; scene->version[scene->version_size] = 0;
        return 0;
    case 0x0d:
        return presentation(scene,row);
    case 0x17: case 0x50: case 0x51: case 0x52: case 0x14: case 0x19: case 0x5a:
    {
        int result = miyako_ui_event(&scene->ui, row);
        if (!result && row->op==0x17) { scene->menu.focus=-1;scene->menu.pressed=0; }
        if (!result && row->op == 0x50) scene->display.next_condition = -1;
        return result;
    }
    case 0x25:
        scene->ui.next_condition = ((unsigned)row->arg << 8) | (row->values[0] >> 8);
        return miyako_display_event(&scene->display, row);
    default: {
        int result = miyako_display_event(&scene->display, row);
        if (!result && (row->op == 0x54 || row->op == 0x61)) scene->ui.next_condition = -1;
        return result;
    }
    }
}

static int valid_surface(const MiyakoSurface *surface) {
    return surface && surface->pixels && surface->width > 0 && surface->height > 0 &&
        surface->width <= 8192 && surface->height <= 8192 && surface->stride >= surface->width * 4 &&
        (size_t)surface->stride <= SIZE_MAX / (size_t)surface->height;
}

int miyako_scene_blit(MiyakoSurface *dst, const MiyakoSurface *src, int32_t origin_x,
                     int32_t origin_y, int32_t x, int32_t y, int32_t width, int32_t height,
                     unsigned opacity, int color_key) {
    if (!valid_surface(dst) || !valid_surface(src) || width < 0 || height < 0 || opacity > 16) return -46;
    int64_t left = x, top = y, right = (int64_t)x + width, bottom = (int64_t)y + height;
    if (left < 0) left = 0;
    if (top < 0) top = 0;
    if (left < origin_x) left = origin_x;
    if (top < origin_y) top = origin_y;
    if (right > dst->width) right = dst->width;
    if (bottom > dst->height) bottom = dst->height;
    if (right > (int64_t)origin_x + src->width) right = (int64_t)origin_x + src->width;
    if (bottom > (int64_t)origin_y + src->height) bottom = (int64_t)origin_y + src->height;
    if (left >= right || top >= bottom) return 0;
    for (int64_t row = top; row < bottom; ++row) {
        uint8_t *output = dst->pixels + (size_t)row * dst->stride + (size_t)left * 4;
        const uint8_t *input = src->pixels + (size_t)(row - origin_y) * src->stride + (size_t)(left - origin_x) * 4;
        for (int64_t col = left; col < right; ++col, input += 4, output += 4) {
            if (color_key && input[0] == 255 && input[1] == 0 && input[2] == 255) continue;
            /* 0x40f460/0x40fe60: native inverse alpha maps to straight alpha,
               then alpha*opacity is divided by 255*16 with integer truncation. */
            unsigned alpha = color_key ? 255u : input[3];
            unsigned coefficient = alpha * opacity;
            if (!coefficient) continue;
            for (int channel = 0; channel < 3; ++channel)
                output[channel] = (uint8_t)((output[channel] * (4080 - coefficient) + input[channel] * coefficient) / 4080);
            output[3] = 255;
        }
    }
    return 0;
}

static int fill(MiyakoSurface *dst, const MiyakoDisplayItem *item, unsigned opacity) {
    /* 18 RGB entries from this executable's 0x45c110 table, native G/R/B order. */
    static const uint8_t colors[18][3] = {
        {0,0,0},{0,0,255},{0,255,0},{0,255,255},{255,0,0},{255,0,255},
        {255,255,0},{255,255,255},{78,133,40},{204,204,255},{68,119,0},
        {127,255,127},{204,204,204},{255,0,0},{16,16,16},{77,0,192},{71,14,106},{109,90,102}
    };
    unsigned index = (unsigned)item->flags & 63;
    if (index >= 18 || opacity > 16) return -48;
    int64_t left = item->x, top = item->y, right = left + item->width, bottom = top + item->height;
    if (left < 0) left = 0;
    if (top < 0) top = 0;
    if (right > dst->width) right = dst->width;
    if (bottom > dst->height) bottom = dst->height;
    const uint8_t *color = colors[index];
    const uint8_t rgb[3] = {color[1], color[0], color[2]};
    for (int64_t y = top; y < bottom; ++y)
        for (int64_t x = left; x < right; ++x) {
            uint8_t *pixel = dst->pixels + (size_t)y * dst->stride + (size_t)x * 4;
            for (unsigned c = 0; c < 3; ++c) pixel[c] = (uint8_t)((pixel[c] * (16 - opacity) + rgb[c] * opacity) >> 4);
            pixel[3] = 255;
        }
    return 0;
}

int miyako_scene_items(MiyakoScene *scene, MiyakoSurface *dst,
                       const MiyakoDisplayItem *items, unsigned count) {
    if (!scene || !valid_surface(dst) || (!items && count) || count > MIYAKO_DISPLAY_LIMIT) return -40;
    for (unsigned i = 0; i < count; ++i) {
        const MiyakoDisplayItem *item = &items[i];
        int visible = miyako_display_visible(scene->display.vm, item->condition);
        if (visible < 0) return -49;
        if (!visible) continue;
        if (item->flags == 0x14) {
            MiyakoInstruction text;
            if (miyako_mes_instruction(&item->text_mes, item->text_position, &text) != 1 || text.op != 0x4e) return -50;
            /* Empty entries describe dialogue/name style, not literal text. */
            if (text.text_size) return -51;
            continue;
        }
        if (item->width < 0 || item->height < 0) return -46;
        unsigned opacity = (item->flags & 0x80) && scene->translucent ? (unsigned)scene->opacity : 16;
        int result;
        if (item->flags & 0x40) {
            if (opacity != 16 && item->source_y) {
                if (item->source_y < 0 || item->source_y > 16) return -48;
                opacity = (unsigned)item->source_y;
            }
            result = fill(dst, item, opacity);
        } else {
            unsigned slot = (unsigned)item->flags & 127;
            if (slot == 9 || slot >= MIYAKO_SCENE_SLOTS) return -52;
            MiyakoImageSlot *image = &scene->slots[slot];
            if (!image->image.pixels) continue; /* native invalid/empty handle */
            result = miyako_scene_blit(dst, &image->image, item->source_x, item->source_y,
                item->x, item->y, item->width, item->height, opacity, image->metadata.pixel_size != 4);
        }
        if (result) return result;
    }
    return 0;
}

int miyako_scene_compose(MiyakoScene *scene, MiyakoSurface *dst, int template_index) {
    if (!scene || !valid_surface(dst) || template_index < -1 || template_index >= MIYAKO_TEMPLATE_COUNT) return -40;
    if (scene->settings) {
        int32_t translucent, opacity;
        if (miyako_settings_get(scene->settings, 10, &translucent) ||
            miyako_settings_get(scene->settings, 11, &opacity) ||
            miyako_scene_window_style(scene, translucent != 0, opacity)) return -53;
    }
    MiyakoImageSlot *background = &scene->slots[0];
    miyako_clear(dst, 0xff000000);
    int result = 0;
    if (background->image.pixels) {
        result = miyako_scene_blit(dst, &background->image, 0, 0, 0, 0,
                                  dst->width, dst->height, 16, background->metadata.pixel_size != 4);
    }
    if (!result) result = miyako_scene_items(scene, dst, scene->display.lists[0], scene->display.counts[0]);
    if (!result && template_index >= 0)
        result = miyako_scene_items(scene, dst, scene->display.templates[template_index], scene->display.template_counts[template_index]);
    if (!result) scene->display.pending_composition = 0;
    return result;
}
