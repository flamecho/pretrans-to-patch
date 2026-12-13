#ifndef MIYAKO_SCENE_H
#define MIYAKO_SCENE_H
#include "miyako_bootstrap.h"
#include "miyako_display.h"
#include "miyako_render.h"
#include "miyako_ui.h"
#include "miyako_settings.h"
#include "miyako_timeline.h"
#include "miyako_bgm.h"
#include "miyako_winset.h"
#include "miyako_movie.h"
#include "miyako_skip.h"
#include "miyako_sakura.h"
#include "miyako_voice.h"
#include "miyako_title.h"
#include "miyako_menu.h"
#include "miyako_breakup.h"

enum { MIYAKO_SCENE_SLOTS = 15, MIYAKO_SCENE_MEMORY = 96 * 1024 * 1024 };
enum { MIYAKO_SCRIPT_LIMIT = 400, MIYAKO_SCRIPT_MEMORY = 8 * 1024 * 1024 };
/* A successful callback transfers a malloc-owned immutable MES to the scene.
   On failure any non-NULL returned allocation is also freed by the scene. */
typedef int (*MiyakoSceneScriptLoad)(void *user, const char *key,
                                    uint8_t **bytes, size_t *size);
typedef struct {
    MiyakoMes mes;
    char key[128];
    int owned;
} MiyakoScriptSlot;
typedef int (*MiyakoSceneLoad)(void *user, const char *normalized_key,
                              MiyakoSurface *surface, MiyakoCrx *metadata);
/* Vita keeps its fixed viewport; the backend acknowledges script mode state.
   Returning failure must leave the backend's previous state unchanged. */
typedef int (*MiyakoSceneMode)(void *user, int logical_mode, int hotkey_enabled);
typedef struct {
    MiyakoSurface image;
    MiyakoCrx metadata;
    char key[128];
} MiyakoImageSlot;
typedef struct {
    int active, mask, polls;
    uint64_t next_ms, last_ms;
    size_t command_position;
} MiyakoSoundWait;
/* Captured representation of currently implemented interpreter state at0x1a.
   This is NOT the PC0x29d8 disk layout. No callbacks, audio handles, mutable
   pixels, settings or global flag banks95/97/98/100 belong to this snapshot.
   MES views remain valid until scene_free, just like captured text templates.
   Save serialization and restoration remain explicit unsupported consumers. */
typedef struct {
    MiyakoMes mes;
    char script_key[128];
    unsigned script_index;
    int current_term;
    size_t resume_position, command_position;
    uint32_t message_id;
    unsigned message_count;
    uint16_t message_history[1000];
    uint8_t variables[1000], read_marks[1024];
    char image_keys[11][128];
    MiyakoDisplay display;
    uint8_t cancel_label[32], confirm_label[32];
    size_t cancel_label_size, confirm_label_size;
    int window_visible, window_mode, sound_wait_skip_allowed;
    int requested_track, requested_attenuation, requested_once;
} MiyakoCheckpoint;
typedef struct {
    MiyakoDisplay display;
    MiyakoUi ui;
    MiyakoImageSlot slots[MIYAKO_SCENE_SLOTS];
    MiyakoImageSlot backlog; /* 0x1c/211 loads a separate handle, not display slot15. */
    MiyakoImageSlot winset_back;
    MiyakoSettings *settings;
    MiyakoBgm bgm;
    MiyakoSfx sfx;
    MiyakoWinset winset;
    MiyakoMovie movie;
    MiyakoSkip skip;
    MiyakoSakura sakura;
    unsigned animation_gate; /* Native0xbc00b4; distinct from settings/teardown. */
    MiyakoVoice voice;
    MiyakoTitle title;
    MiyakoMenu menu;
    MiyakoBreakup breakup;
    MiyakoSoundWait sound_wait;
    int sound_wait_skip_allowed; /* Native0x91bcb0, written by0x16(13,n). */
    MiyakoCheckpoint *checkpoint;
    unsigned checkpoint_gate; /* Native0xbc0098: unsigned first byte of0x1a. */
    unsigned checkpoint_captures;
    uint8_t cancel_label[32], confirm_label[32];
    size_t cancel_label_size, confirm_label_size;
    MiyakoSceneMode apply_mode;
    void *mode_user;
    int logical_mode, mode_hotkey_enabled;
    MiyakoTimeline timeline;
    MiyakoSceneLoad load;
    void *load_user;
    MiyakoSceneScriptLoad script_load;
    void *script_user;
    MiyakoBootstrap script_names;
    MiyakoScriptSlot scripts[MIYAKO_SCRIPT_LIMIT];
    unsigned script_count, current_script, script_switches;
    size_t script_bytes;
    int current_term;
    size_t resident_bytes;
    int translucent, opacity;
    int present_pending, window_visible, window_mode;
    unsigned presents, button_reset_count;
    uint8_t version[128];
    size_t version_size;
} MiyakoScene;

void miyako_scene_init(MiyakoScene *scene, MiyakoVm *vm, MiyakoSceneLoad load, void *user);
void miyako_scene_free(MiyakoScene *scene);
int miyako_scene_bind_settings(MiyakoScene *scene, MiyakoSettings *settings);
int miyako_scene_bind_skip(MiyakoScene *scene, uint32_t identity,
                           MiyakoSettingsRead read, MiyakoSettingsWrite write, void *user);
/* Square maps the original skip hotkey; R maps Ctrl, Circle cancels. */
int miyako_scene_skip_input(MiyakoScene *scene, int held, int toggle, int cancel);
int miyako_scene_bind_mode(MiyakoScene *scene, MiyakoSceneMode apply, void *user);
int miyako_scene_bind_bgm(MiyakoScene *scene, const MiyakoBootstrap *names,
                           const MiyakoBgmBackend *backend, void *user);
int miyako_scene_bind_sfx(MiyakoScene *scene, const MiyakoBootstrap *names,
                           const MiyakoSfxBackend *backend, void *user);
int miyako_scene_bind_movie(MiyakoScene *scene, const MiyakoMovieBackend *backend, void *user);
int miyako_scene_bind_voice(MiyakoScene *scene, const MiyakoVoiceBackend *backend, void *user);
/* 0x3c/3d are input labels. A successful lookup consumes only that label. */
int miyako_scene_wait_input(MiyakoScene *scene, int confirm, int cancel);
/* Native key codes: arrows25..28, Enter0d, Escape1b. Return1 after a jump. */
int miyako_scene_menu_key(MiyakoScene *scene, unsigned key);
/* Pointer motion/down updates three-state art; release confirms its hit. */
int miyako_scene_menu_pointer(MiyakoScene *scene, int x, int y, int held, int release);
/* Initial MES and names borrow caller storage until scene_free. Loaded scripts
   remain immutable/resident for template references until the session resets. */
int miyako_scene_bind_scripts(MiyakoScene *scene, const uint8_t *initial_key, size_t length,
                              const MiyakoBootstrap *names, MiyakoSceneScriptLoad load, void *user);
int miyako_scene_event(void *user, const MiyakoInstruction *row);
/* Explicit configuration, pending a complete port of the original settings. */
int miyako_scene_window_style(MiyakoScene *scene, int translucent, int opacity);
int miyako_scene_load_slot(MiyakoScene *scene, unsigned slot, const uint8_t *key, size_t length);
/* Native 24-bit color key or 32-bit alpha, crop and 16-level mix. No scaling. */
int miyako_scene_blit(MiyakoSurface *dst, const MiyakoSurface *src, int32_t origin_x,
                     int32_t origin_y, int32_t x, int32_t y, int32_t width, int32_t height,
                     unsigned opacity, int color_key);
int miyako_scene_items(MiyakoScene *scene, MiyakoSurface *dst,
                       const MiyakoDisplayItem *items, unsigned count);
/* Background + main display list, optionally followed by a captured template. */
int miyako_scene_compose(MiyakoScene *scene, MiyakoSurface *dst, int template_index);
/* Presented frame is separate from unpresented resource/list changes. */
int miyako_scene_frame(MiyakoScene *scene, MiyakoSurface *dst);
/* Returns1 when a timed VM wait completes,0 while waiting, negative on error. */
int miyako_scene_tick(MiyakoScene *scene, uint64_t now_ms, int confirm);
#endif
