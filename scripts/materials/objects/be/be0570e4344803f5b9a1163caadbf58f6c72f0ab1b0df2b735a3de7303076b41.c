#include "miyako_resources.h"
#include "miyako_vm.h"
#include "miyako_display.h"
#include "miyako_scene.h"
#include "vita_audio.h"
#include "vita_movie.h"
#include <psp2/ctrl.h>
#include <psp2/display.h>
#include <psp2/kernel/processmgr.h>
#include <psp2/kernel/sysmem.h>
#include <psp2/io/dirent.h>
#include <psp2/io/fcntl.h>
#include <psp2/io/stat.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Development resource inspector; explicitly does not claim complete gameplay. */
unsigned int _newlib_heap_size_user = 192 * 1024 * 1024;
static const char *root = "ux0:data/miyako_tsukiyomi";
static char images[3000][192], scripts[400][192];
static int image_count, script_count;
static int image_index, script_index, page_index, font_index, trace_mode;
static int page_count, data_status, render_status, audio_enabled;
static int last_trace;
static unsigned choice_index;
static size_t page_positions[8192], name_positions[8192];
static size_t voice_positions[8192];
static uint8_t *mes_bytes, *font_bytes, *bootstrap_bytes;
static size_t mes_size, font_size, bootstrap_size;
static MiyakoBootstrap bootstrap;
static MiyakoMes mes;
static MiyakoVm vm;
static MiyakoScene native_scene;
static MiyakoSettings settings;
static MiyakoSurface scene, image;
static MiyakoCrx image_meta;
static uint8_t palette[16][4];
static int vita_logical_mode, vita_mode_hotkey_enabled;

static int apply_display_mode(void *user, int logical_mode, int hotkey_enabled) {
    (void)user;
    if ((logical_mode != 0 && logical_mode != 1) ||
        (hotkey_enabled != 0 && hotkey_enabled != 1) || !scene.pixels ||
        scene.width != 1024 || scene.height != 576 || scene.stride != 4096) return -1;
    /* There is no desktop/window pair on Vita. Both script choices use the
       established viewport; this adapter never destroys render/audio state. */
    vita_logical_mode = logical_mode;
    vita_mode_hotkey_enabled = hotkey_enabled;
    return 0;
}

static int ends_with(const char *name, const char *suffix) {
    size_t a = strlen(name), b = strlen(suffix);
    if (a < b) return 0;
    for (size_t i = 0; i < b; ++i) {
        char ch = name[a - b + i];
        if (ch >= 'A' && ch <= 'Z') ch += 32;
        if (ch != suffix[i]) return 0;
    }
    return 1;
}

static int scan(const char *relative, int depth) {
    if (depth > 5) return -1;
    char path[512];
    int n = snprintf(path,sizeof(path),"%s/%s",root,relative);
    if (n < 0 || (size_t)n >= sizeof(path)) return -2;
    SceUID dir = sceIoDopen(path);
    if (dir < 0) return -3;
    int result = 0;
    for (;;) {
        SceIoDirent entry;
        memset(&entry,0,sizeof(entry));
        int got = sceIoDread(dir,&entry);
        if (got < 0) { result = -4; break; }
        if (!got) break;
        if (!strcmp(entry.d_name,".") || !strcmp(entry.d_name,"..")) continue;
        char child[192];
        n = snprintf(child,sizeof(child),"%s/%s",relative,entry.d_name);
        if (n < 0 || (size_t)n >= sizeof(child)) { result = -5; break; }
        if (SCE_S_ISDIR(entry.d_stat.st_mode)) {
            result = scan(child,depth + 1);
            if (result) break;
        } else if (ends_with(child,".crx")) {
            if (image_count >= 3000) { result = -6; break; }
            strcpy(images[image_count++],child);
        } else if (ends_with(child,".mes")) {
            if (script_count >= 400) { result = -7; break; }
            strcpy(scripts[script_count++],child);
        }
    }
    sceIoDclose(dir);
    return result;
}

static int compare_paths(const void *a, const void *b) { return strcmp(a,b); }

static int load_image(void) {
    miyako_free_surface(&image);
    if (!image_count) return -1;
    char path[512];
    snprintf(path,sizeof(path),"%s/%s",root,images[image_index]);
    return miyako_load_crx(path,&image,&image_meta);
}

static int load_font(void) {
    free(font_bytes); font_bytes = NULL; font_size = 0;
    return miyako_load_font(root,font_index,&font_bytes,&font_size);
}

static int load_scene_image(void *user, const char *key, MiyakoSurface *output, MiyakoCrx *metadata) {
    (void)user;
    /* Resolve against actual directory entries, including extension/case. */
    for (int i = 0; i < image_count; ++i) {
        size_t length = strlen(images[i]);
        char normalized[192];
        if (length <= 16 || miyako_resource_key(normalized, sizeof(normalized),
            (const uint8_t *)images[i] + 12, length - 16)) continue;
        if (strcmp(normalized, key)) continue;
        char path[512];
        int n = snprintf(path, sizeof(path), "%s/%s", root, images[i]);
        if (n < 0 || (size_t)n >= sizeof(path)) return -1;
        return miyako_load_crx(path, output, metadata);
    }
    return -2;
}

static int select_startup_script(void) {
    char path[512];
    snprintf(path, sizeof(path), "%s/AdvData/DAT/names.dat", root);
    int status = miyako_read_file(path, &bootstrap_bytes, &bootstrap_size, 4 * 1024 * 1024);
    if (status) return status;
    status = miyako_bootstrap_open(&bootstrap, bootstrap_bytes, bootstrap_size);
    if (status) return status - 200;
    char start[128];
    if (miyako_resource_key(start, sizeof(start), bootstrap.scripts[0], strlen((const char *)bootstrap.scripts[0]))) return -210;
    for (int i = 0; i < script_count; ++i) {
        size_t length = strlen(scripts[i]);
        char normalized[192];
        if (length <= 16 || miyako_resource_key(normalized, sizeof(normalized),
            (const uint8_t *)scripts[i] + 12, length - 16)) continue;
        if (!strcmp(normalized, start)) { script_index = i; return 0; }
    }
    return -211;
}

static int settings_path(char *path, size_t size, unsigned slot, void *user) {
    if (slot > 1) return -1;
    int n = snprintf(path, size, "%s/port_state/%s-%c.bin", root,
                     user ? (const char *)user : "settings-v1",slot ? 'b' : 'a');
    return n < 0 || (size_t)n >= size ? -1 : 0;
}
static int read_settings(void *user, unsigned slot, uint8_t *data, size_t size) {
    char path[512];
    if (settings_path(path, sizeof(path), slot, user)) return -1;
    FILE *file = fopen(path, "rb");
    if (!file) return errno == ENOENT ? 1 : -1;
    int result = fread(data, 1, size, file) == size && fgetc(file) == EOF && !ferror(file) ? 0 : -2;
    if (fclose(file)) result = -3;
    return result;
}
static int write_settings(void *user, unsigned slot, const uint8_t *data, size_t size) {
    char path[512], directory[512];
    if (settings_path(path, sizeof(path), slot, user)) return -1;
    int n = snprintf(directory, sizeof(directory), "%s/port_state", root);
    if (n < 0 || (size_t)n >= sizeof(directory)) return -1;
    SceIoStat stat;
    memset(&stat, 0, sizeof(stat));
    if (sceIoGetstat(directory, &stat) < 0) {
        if (sceIoMkdir(directory, 0777) < 0 || sceIoGetstat(directory, &stat) < 0) return -2;
    }
    if (!SCE_S_ISDIR(stat.st_mode)) return -2;
    SceUID file = sceIoOpen(path, SCE_O_WRONLY | SCE_O_CREAT | SCE_O_TRUNC, 0666);
    if (file < 0) return -3;
    size_t done = 0;
    int result = 0;
    while (done < size) {
        SceSSize count = sceIoWrite(file, data + done, (SceSize)(size - done));
        if (count <= 0 || (size_t)count > size - done) { result = -4; break; }
        done += (size_t)count;
    }
    if (!result && sceIoSyncByFd(file, 0) < 0) result = -5;
    if (sceIoClose(file) < 0) result = -6;
    return result;
}
static int setting_effect(void *user, unsigned index, int32_t value) {
    (void)user;
    if (index!=7) return -1;
    if (native_scene.bgm.bound && miyako_bgm_level(&native_scene.bgm,value)) return -1;
    return miyako_audio_music_level(value);
}

static int winset_focus=-1;
static int load_vm_script(void *user,const char *key,uint8_t **bytes,size_t *size) {
    (void)user;
    int found=-1;
    for (int i=0;i<script_count;++i) {
        size_t length=strlen(scripts[i]);
        char candidate[128];
        if (length<=16 || miyako_resource_key(candidate,sizeof(candidate),
            (const uint8_t *)scripts[i]+12,length-16)) continue;
        if (!strcmp(candidate,key)) {
            if (found>=0) return -1;
            found=i;
        }
    }
    if (found<0) return -1;
    char path[512];
    int count=snprintf(path,sizeof(path),"%s/%s",root,scripts[found]);
    if (count<0 || (size_t)count>=sizeof(path)) return -1;
    return miyako_read_file(path,bytes,size,4*1024*1024);
}
static int reset_vm(void) {
    if (native_scene.skip.loaded) {
        int saved=miyako_skip_flush(&native_scene.skip);
        if (saved) { vm.error=saved;return saved; }
    }
    if (settings.loaded) {
        int saved = miyako_settings_flush(&settings);
        if (saved) { vm.error = saved; return saved; }
    }
    settings.loaded = 0;
    if (miyako_movie_close(&native_scene.movie)) { vm.error=-98;return -98; }
    if (miyako_bgm_close(&native_scene.bgm)) { vm.error=-91; return -91; }
    if (miyako_sfx_close(&native_scene.sfx)) { vm.error=-94; return -94; }
    if (miyako_voice_close(&native_scene.voice)) { vm.error=-130; return -130; }
    miyako_scene_free(&native_scene);
    audio_enabled=0;
    int result = miyako_vm_init(&vm,mes_bytes,mes_size);
    choice_index = 0;
    winset_focus=-1;
    if (!result) {
        miyako_scene_init(&native_scene,&vm,load_scene_image,NULL);
        miyako_sakura_init(&native_scene.sakura,(uint32_t)sceKernelGetProcessTimeWide());
        result = miyako_scene_bind_mode(&native_scene,apply_display_mode,NULL);
        if (result) { vm.error = result; return result; }
        if (!bootstrap_bytes || !bootstrap_size) { vm.error = -212; return -212; }
        size_t key_length=strlen(scripts[script_index]);
        if (key_length<=16) { vm.error=-110;return -110; }
        result=miyako_scene_bind_scripts(&native_scene,(const uint8_t *)scripts[script_index]+12,
            key_length-16,&bootstrap,load_vm_script,NULL);
        if (result) { vm.error=result;return result; }
        result=miyako_scene_bind_bgm(&native_scene,&bootstrap,miyako_audio_bgm_backend(),(void *)root);
        if (result) { vm.error=result; return result; }
        result=miyako_scene_bind_sfx(&native_scene,&bootstrap,miyako_audio_sfx_backend(),(void *)root);
        if (result) { vm.error=result; return result; }
        result=miyako_scene_bind_voice(&native_scene,miyako_audio_voice_backend(),(void *)root);
        if (result) { vm.error=result;return result; }
        result=miyako_scene_bind_movie(&native_scene,miyako_vita_movie_backend(),(void *)root);
        if (result) { vm.error=result;return result; }
        result = miyako_settings_open(&settings, &vm, miyako_settings_crc(bootstrap_bytes, bootstrap_size),
            read_settings, write_settings, NULL, setting_effect, NULL);
        if (result < 0) { vm.error = result; return result; }
        result = miyako_scene_bind_settings(&native_scene,&settings);
        if (result) { vm.error = result; return result; }
        result=miyako_scene_bind_skip(&native_scene,miyako_settings_crc(bootstrap_bytes,bootstrap_size),
                                      read_settings,write_settings,(void *)"read-v1");
        if (result) { vm.error=result;return result; }
        vm.event = miyako_scene_event;
        vm.user = &native_scene;
        result = 0;
    }
    return result;
}

static int load_script(void) {
    /* Save before releasing the MES to keep failed loads from using stale refs. */
    if (native_scene.skip.loaded) {
        int saved=miyako_skip_flush(&native_scene.skip);
        if (saved) { vm.error=saved;return saved; }
    }
    if (settings.loaded) {
        int result = miyako_settings_flush(&settings);
        if (result) { vm.error = result; return result; }
    }
    settings.loaded = 0;
    if (miyako_movie_close(&native_scene.movie)) { vm.error=-98;return -98; }
    if (miyako_bgm_close(&native_scene.bgm)) { vm.error=-91; return -91; }
    if (miyako_sfx_close(&native_scene.sfx)) { vm.error=-94; return -94; }
    if (miyako_voice_close(&native_scene.voice)) { vm.error=-130; return -130; }
    miyako_scene_free(&native_scene); memset(&native_scene, 0, sizeof(native_scene));
    audio_enabled=0;
    memset(&vm, 0, sizeof(vm));
    free(mes_bytes); mes_bytes = NULL; mes_size = 0; page_count = 0; page_index = 0;
    if (!script_count) return -1;
    char path[512];
    snprintf(path,sizeof(path),"%s/%s",root,scripts[script_index]);
    int result = miyako_read_file(path,&mes_bytes,&mes_size,4 * 1024 * 1024);
    if (result) return result;
    if (miyako_mes_open(&mes,mes_bytes,mes_size)) return -10;
    uint32_t counts[256];
    if (miyako_mes_validate(&mes,counts)) return -11;
    size_t previous_name = 0, previous_voice = 0;
    for (size_t pos = 2; pos < mes.code_size;) {
        MiyakoInstruction row;
        int next = miyako_mes_instruction(&mes,pos,&row);
        if (next < 0) return -12;
        if (!next) break;
        if (row.op == 0x4d) {
            if (page_count == 8192) return -13;
            page_positions[page_count] = pos;
            name_positions[page_count] = previous_name;
            voice_positions[page_count++] = previous_voice;
        }
        if (row.op == 0x37) previous_voice=pos;
        if (row.op == 7) previous_voice=0;
        previous_name = row.op == 0x4c ? pos : 0;
        pos += row.size;
    }
    last_trace = reset_vm();
    return last_trace;
}

static void draw_text_at(size_t position, int x, int y, int width, int height) {
    MiyakoInstruction row;
    if (miyako_mes_instruction(&mes,position,&row) != 1) { render_status = -101; return; }
    uint8_t text[4096];
    if (row.text_size >= sizeof(text)) { render_status = -102; return; }
    for (size_t i = 0; i < row.text_size; ++i) text[i] = row.text[i] + 0x20;
    MiyakoFont font = {font_bytes,font_size,palette};
    int result = miyako_text(&scene,&font,text,row.text_size,x,y,width,height,30);
    if (result) render_status = result;
}

static void draw_vm_text(const uint8_t *text, size_t length, int x, int y, int width, int height) {
    MiyakoFont font = {font_bytes,font_size,palette};
    int result = miyako_text(&scene,&font,text,length,x,y,width,height,30);
    if (result) render_status = result;
}

static void draw(void) {
    miyako_clear(&scene,0xff201820);
    int scene_status = 0;
    if (trace_mode) scene_status = miyako_scene_frame(&native_scene,&scene);
    else if (image.pixels) miyako_blit(&scene,&image,image_meta.offset_x,image_meta.offset_y);
    if (trace_mode && last_trace>=0 && (native_scene.movie.active || native_scene.title.active || native_scene.menu.active || native_scene.breakup.active)) {
        render_status=scene_status;return;
    }
    if (trace_mode && last_trace>=0 && (native_scene.winset.active ||
        (native_scene.timeline.active && native_scene.timeline.mode==2))) {
        /* Keep the native interaction visible; diagnostic panels used to
           cover the entire lower menu. The port's fixed viewport is retained. */
        miyako_ascii(&scene,"D-PAD SELECT   X CONFIRM   TRIANGLE RESOURCE LAB",16,560,0xffffffff);
        render_status=scene_status;return;
    }
    miyako_rect(&scene,0,0,1024,60,0xe81a1420);
    miyako_ascii(&scene,"MIYAKO PSV RESOURCE LAB - DEVELOPMENT - NOT GAMEPLAY",18,10,0xffe0d5f5);
    char line[180];
    snprintf(line,sizeof(line),"IMAGES %d   SCRIPTS %d   FONT %d   DATA %d   AUDIO %d",
             image_count,script_count,font_index,data_status,miyako_audio_status());
    miyako_ascii(&scene,line,18,28,0xffdddddd);
    miyako_rect(&scene,0,350,1024,226,0xe8201824);
    render_status = scene_status;
    if (trace_mode) {
        snprintf(line,sizeof(line),"STRICT SCRIPT VM TRACE   STATE %d   OP %02X   OFFSET %06X",
                 last_trace,vm.error_opcode,(unsigned)vm.error_position);
        miyako_ascii(&scene,line,24,372,0xffddbbff);
        snprintf(line,sizeof(line),"EXECUTED %lu   POSITION %06X   MODE %d   HOTKEY %d",
                 (unsigned long)vm.executed,(unsigned)vm.position,vita_logical_mode,vita_mode_hotkey_enabled);
        miyako_ascii(&scene,line,24,394,0xffffffff);
        snprintf(line,sizeof(line),"WINDOW %u ITEMS   BUTTON TEMPLATES %u %u   X STEP",
                 native_scene.display.template_counts[0], native_scene.ui.template_counts[1], native_scene.ui.template_counts[2]);
        miyako_ascii(&scene,line,24,414,0xffffffff);
        if (last_trace == MIYAKO_VM_CHOICE && font_bytes) {
            unsigned first = choice_index / 4 * 4;
            for (unsigned i = first; i < vm.choice_count && i < first + 4; ++i) {
                int y = 438 + (int)(i - first) * 28;
                if (i == choice_index) miyako_rect(&scene,44,y,936,28,0xff564368);
                draw_vm_text(vm.choices[i].text,vm.choices[i].text_size,56,y+1,912,28);
            }
        } else if ((last_trace == MIYAKO_VM_TEXT || last_trace == MIYAKO_VM_CLICK) && font_bytes) {
            draw_vm_text(vm.body,vm.body_size,64,440,890,90);
        } else if (last_trace == MIYAKO_VM_TIMED) {
            snprintf(line,sizeof(line),"TIMED OP %02X   MIX %u/256   WAITING FOR NATIVE TIMING",
                     vm.last_opcode,native_scene.timeline.phase);
            miyako_ascii(&scene,line,24,440,0xffffffff);
        } else {
            miyako_ascii(&scene,"UNSUPPORTED OPERATIONS STOP. FULL ENGINE IMPLEMENTATION IS PENDING.",24,440,0xffffffff);
        }
    } else if (page_count && font_bytes) {
        snprintf(line,sizeof(line),"RESOURCE RECORD %d OF %d - SOURCE ORDER ONLY",page_index + 1,page_count);
        miyako_ascii(&scene,line,24,358,0xffddbbff);
        if (name_positions[page_index]) draw_text_at(name_positions[page_index],64,379,890,30);
        draw_text_at(page_positions[page_index],64,410,890,120);
    } else if (mes_bytes) {
        miyako_ascii(&scene,"NATIVE STARTUP SCRIPT LOADED FROM NAMES.DAT",30,390,0xffffffff);
        miyako_ascii(&scene,"TRIANGLE: STRICT VM    X: CONTINUE TO NEXT PRESENTATION",30,414,0xffffffff);
        miyako_ascii(&scene,"INITIALIZATION AND GAMEPLAY ARE STILL IN DEVELOPMENT",30,438,0xffffffff);
    } else {
        miyako_ascii(&scene,"EXTERNAL ACCEPTED PC DATA REQUIRED",30,390,0xffffffff);
        miyako_ascii(&scene,"UX0:DATA/MIYAKO_TSUKIYOMI/ADVDATA",30,414,0xffffffff);
        miyako_ascii(&scene,"MISSING OR INVALID FILES ARE REPORTED BY DATA STATUS",30,438,0xffffffff);
    }
    if (render_status) {
        snprintf(line,sizeof(line),"TEXT STATUS %d - UNSUPPORTED MACRO OR LAYOUT IS NOT HIDDEN",render_status);
        miyako_ascii(&scene,line,24,532,0xff88aaff);
    }
    miyako_ascii(&scene,"X NEXT TEXT   LEFT PREV   UP DOWN IMAGE   SQUARE SCRIPT   L R FONT",16,548,0xffddddee);
    miyako_ascii(&scene,"TRIANGLE VM TRACE   O MUSIC   SELECT VOICE   SELECT START EXIT",16,563,0xffddddee);
}

int main(void) {
    int exit_status = 1;
    SceUID display_memory = -1;
    void *base = NULL;
    scene = (MiyakoSurface){calloc(1024 * 576,4),1024,576,4096};
    if (!scene.pixels) goto done;
    display_memory = sceKernelAllocMemBlock("miyako_display",SCE_KERNEL_MEMBLOCK_TYPE_USER_CDRAM_RW,4 * 1024 * 1024,NULL);
    if (display_memory < 0 || sceKernelGetMemBlockBase(display_memory,&base) < 0) goto done;
    if (sceCtrlSetSamplingMode(SCE_CTRL_MODE_DIGITAL) < 0) goto done;
    if (miyako_load_palette(root,0,7,palette)) goto done;
    data_status = scan("AdvData/GRP",0);
    int script_status = scan("AdvData/MES",0);
    if (script_status) data_status = script_status;
    qsort(images,(size_t)image_count,sizeof(images[0]),compare_paths);
    qsort(scripts,(size_t)script_count,sizeof(scripts[0]),compare_paths);
    for (int i = 0; i < image_count; ++i) if (ends_with(images[i],"/bg30w.crx")) image_index = i;
    int status = load_font(); if (status) data_status = status;
    status = load_image(); if (status) data_status = status;
    status = select_startup_script();
    if (!status) status = load_script();
    if (status) data_status = status;
    uint32_t previous = 0;
    int buffer_index = 0, dirty = 1;
    for (;;) {
        uint32_t pressed = 0;
        uint32_t released = 0;
        SceCtrlData pad;
        memset(&pad,0,sizeof(pad));
        if (sceCtrlPeekBufferPositive(0,&pad,1) > 0) {
            pressed = pad.buttons & ~previous;
            released = previous & ~pad.buttons;
            previous = pad.buttons;
            if ((pad.buttons & (SCE_CTRL_SELECT | SCE_CTRL_START)) == (SCE_CTRL_SELECT | SCE_CTRL_START)) break;
            if (trace_mode && native_scene.skip.loaded) {
                int input=miyako_scene_skip_input(&native_scene,(pad.buttons&SCE_CTRL_RTRIGGER)!=0,
                    (pressed&SCE_CTRL_SQUARE)!=0,(pressed&SCE_CTRL_CIRCLE)!=0);
                if (input) { last_trace=input;vm.error=input;dirty=1; }
            }
            if (pressed & SCE_CTRL_TRIANGLE) {
                trace_mode = !trace_mode;
                if (trace_mode) {
                    last_trace = reset_vm();
                    if (!last_trace) last_trace = miyako_scene_tick(&native_scene,sceKernelGetProcessTimeWide()/1000,0);
                    if (!last_trace) last_trace = miyako_vm_run(&vm,10000);
                } else {
                    int movie_closed=miyako_movie_close(&native_scene.movie);
                    if (movie_closed) {
                        trace_mode=1;last_trace=movie_closed;vm.error=movie_closed;dirty=1;continue;
                    }
                    data_status=miyako_bgm_close(&native_scene.bgm);
                    int stopped=miyako_sfx_close(&native_scene.sfx);
                    if (stopped) data_status=stopped;
                    stopped=miyako_voice_close(&native_scene.voice);
                    if (stopped) data_status=stopped;
                }
                dirty = 1;
            }
            if (trace_mode && native_scene.movie.active && (released&SCE_CTRL_CIRCLE)) {
                int skipped=miyako_movie_skip(&native_scene.movie);
                if (skipped) { last_trace=skipped;vm.error=skipped; }
            }
            if (trace_mode && !vm.error && (pressed&SCE_CTRL_CIRCLE) && vm.timed_waiting) {
                int input=miyako_scene_wait_input(&native_scene,0,1);
                if (input<0) { last_trace=input;vm.error=input; }
                else if (input) last_trace=miyako_vm_run(&vm,10000);
                dirty=1;
            }
            if (trace_mode && native_scene.winset.active && last_trace>=0) {
                if (pressed & (SCE_CTRL_LEFT|SCE_CTRL_RIGHT|SCE_CTRL_UP|SCE_CTRL_DOWN)) {
                    if (winset_focus<0) winset_focus=1;
                    else if (pressed&SCE_CTRL_LEFT) winset_focus=winset_focus==2 ? 1 : 0;
                    else if (pressed&SCE_CTRL_RIGHT) winset_focus=winset_focus==0 ? 1 : 2;
                    else if (pressed&SCE_CTRL_DOWN) winset_focus=3;
                    else winset_focus=winset_focus==3 ? native_scene.winset.selected+1 : 0;
                }
                int x=-1,y=-1;
                if (winset_focus>=0) {
                    const MiyakoWinsetButton *b=&miyako_winset_buttons[winset_focus];
                    x=(b->hit_left+b->hit_right)/2;y=(b->hit_top+b->hit_bottom)/2;
                }
                int input=miyako_winset_input(&native_scene.winset,x,y,
                    (pad.buttons&SCE_CTRL_CROSS)!=0,(pressed&SCE_CTRL_CROSS)!=0);
                if (input) { last_trace=input;vm.error=input; }
            }
            int menu_input=trace_mode && native_scene.menu.active;
            if (menu_input && last_trace>=0) {
                unsigned key=0;
                if (pressed&SCE_CTRL_UP) key=0x26;
                else if (pressed&SCE_CTRL_DOWN) key=0x28;
                else if (pressed&SCE_CTRL_LEFT) key=0x25;
                else if (pressed&SCE_CTRL_RIGHT) key=0x27;
                else if (released&SCE_CTRL_CIRCLE) key=0x1b;
                else if (released&SCE_CTRL_CROSS) key=0x0d;
                if (key) {
                    int input=miyako_scene_menu_key(&native_scene,key);
                    if (input<0) { last_trace=input;vm.error=input; }
                    else if (input) last_trace=miyako_vm_run(&vm,10000);
                    dirty=1;
                }
            }
            if ((pressed & SCE_CTRL_CROSS) && !menu_input && trace_mode && mes_bytes && last_trace >= 0 &&
                last_trace != MIYAKO_VM_TIMED && !native_scene.winset.active &&
                !native_scene.movie.active && !native_scene.title.active && !native_scene.menu.active) {
                if (last_trace == MIYAKO_VM_CHOICE) {
                    int selected = miyako_vm_choose(&vm,choice_index);
                    last_trace = selected ? selected : miyako_vm_run(&vm,10000);
                    choice_index = 0;
                } else last_trace = miyako_vm_run(&vm,10000);
                dirty = 1;
            }
            if ((pressed & SCE_CTRL_CROSS) && !trace_mode && page_count) { page_index = (page_index + 1) % page_count; dirty = 1; }
            if ((pressed & SCE_CTRL_LEFT) && !trace_mode && page_count) { page_index = (page_index + page_count - 1) % page_count; dirty = 1; }
            if (pressed & (SCE_CTRL_UP | SCE_CTRL_DOWN)) {
                if (trace_mode && vm.choice_waiting && vm.choice_count) {
                    choice_index = (choice_index + vm.choice_count + ((pressed & SCE_CTRL_DOWN) ? 1 : -1)) % vm.choice_count;
                } else if (!trace_mode && image_count) {
                    image_index = (image_index + image_count + ((pressed & SCE_CTRL_DOWN) ? 1 : -1)) % image_count;
                    data_status = load_image();
                }
                dirty = 1;
            }
            if ((pressed & SCE_CTRL_SQUARE) && !trace_mode && script_count) {
                script_index = (script_index + 1) % script_count;
                data_status = load_script(); trace_mode = 0; dirty = 1;
            }
            if (!trace_mode && (pressed & (SCE_CTRL_LTRIGGER | SCE_CTRL_RTRIGGER))) {
                font_index = (font_index + 6 + ((pressed & SCE_CTRL_RTRIGGER) ? 1 : -1)) % 6;
                data_status = load_font(); dirty = 1;
            }
            if ((pressed & SCE_CTRL_CIRCLE) && !trace_mode) {
                audio_enabled = !audio_enabled;
                if (audio_enabled) {
                    char path[512]; snprintf(path,sizeof(path),"%s/AdvData/MUSIC/m01.pcm",root);
                    data_status = miyako_audio_start(path,1);
                } else miyako_audio_stop();
                dirty = 1;
            }
            if ((pressed & SCE_CTRL_SELECT) && !trace_mode && page_count && voice_positions[page_index]) {
                MiyakoInstruction voice;
                if (miyako_mes_instruction(&mes,voice_positions[page_index],&voice)==1 && voice.text_size<191) {
                    char key[192],path[512];
                    memcpy(key,voice.text,voice.text_size); key[voice.text_size]=0;
                    const char *start=key;
                    if (*start=='<' || *start=='>') ++start;
                    snprintf(path,sizeof(path),"%s/AdvData/VOICE.DAT",root);
                    data_status=miyako_audio_voice(path,start);
                }
                dirty=1;
            }
        }
        if (trace_mode && mes_bytes && last_trace >= 0) {
            unsigned phase = native_scene.timeline.phase;
            unsigned presents=native_scene.presents;
            int advanced = miyako_scene_tick(&native_scene,sceKernelGetProcessTimeWide()/1000,
                                             (pressed & SCE_CTRL_CROSS) != 0);
            if (advanced < 0) { last_trace=advanced; vm.error=advanced; dirty=1; }
            else if (advanced > 0) { last_trace=miyako_vm_run(&vm,10000); dirty=1; }
            else if (native_scene.timeline.phase != phase || native_scene.presents!=presents) dirty=1;
            if (native_scene.movie.active) dirty=1;
        }
        if (trace_mode && native_scene.skip.loaded &&
            (last_trace==MIYAKO_VM_TEXT || last_trace==MIYAKO_VM_CLICK)) {
            int skip=miyako_skip_poll(&native_scene.skip);
            if (skip<0) { last_trace=skip;vm.error=skip;dirty=1; }
            else if (skip) { last_trace=miyako_vm_run(&vm,10000);dirty=1; }
        }
        if (dirty) {
            draw();
            MiyakoSurface display = {(uint8_t *)base + buffer_index * 2 * 1024 * 1024,960,544,3840};
            if (miyako_vita_viewport(&scene,&display)) break;
            SceDisplayFrameBuf frame = {sizeof(frame),display.pixels,960,SCE_DISPLAY_PIXELFORMAT_A8B8G8R8,960,544};
            if (sceDisplaySetFrameBuf(&frame,SCE_DISPLAY_SETBUF_NEXTFRAME) < 0) break;
            if (sceDisplayWaitSetFrameBuf() < 0) break;
            buffer_index ^= 1; dirty = 0;
        }
        if (sceDisplayWaitVblankStart() < 0) break;
    }
    exit_status = 0;
done:
    if (native_scene.skip.loaded) {
        int saved=miyako_skip_flush(&native_scene.skip);
        if (saved) exit_status=saved;
    }
    if (settings.loaded) {
        int saved = miyako_settings_flush(&settings);
        if (saved) exit_status = saved;
    }
    miyako_audio_stop();
    if (miyako_audio_voice_stop()) exit_status=1;
    if (miyako_movie_close(&native_scene.movie)) exit_status=1;
    if (miyako_audio_sfx_stop()) exit_status=1;
    if (display_memory >= 0) { sceDisplaySetFrameBuf(NULL,SCE_DISPLAY_SETBUF_IMMEDIATE); sceKernelFreeMemBlock(display_memory); }
    miyako_scene_free(&native_scene);
    free(mes_bytes); free(font_bytes); free(bootstrap_bytes); miyako_free_surface(&image); miyako_free_surface(&scene);
    sceKernelExitProcess(exit_status);
    return exit_status;
}
