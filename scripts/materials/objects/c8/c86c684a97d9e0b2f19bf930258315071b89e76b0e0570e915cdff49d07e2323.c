#include <switch.h>
#include <stdio.h>
#include "forwarder_launch.h"

u32 __nx_applet_type = AppletType_Application;
size_t __nx_heap_size = 4 * 1024 * 1024;

static int wait_for_exit(void)
{
    PadState pad;
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    padInitializeDefault(&pad);
    while (appletMainLoop()) {
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & (HidNpadButton_A | HidNpadButton_B | HidNpadButton_Plus)) break;
        consoleUpdate(NULL);
    }
    return 0;
}

int main(void)
{
    struct corkdeck_game_launch launch = {0};
    AppletStorage storage;
    Result rc = romfsInit();
    FILE *file;
    if (R_SUCCEEDED(rc)) {
        rc = MAKERESULT(Module_Libnx, LibnxError_BadInput);
        file = fopen("romfs:/game", "rb");
        if (file) {
            size_t size = fread(&launch, 1, sizeof(launch), file);
            if (corkdeck_game_launch_valid(&launch, size) && fgetc(file) == EOF && !ferror(file)) rc = 0;
            fclose(file);
        }
        romfsExit();
    }
    if (R_SUCCEEDED(rc)) {
        rc = appletCreateStorage(&storage, sizeof(launch));
        if (R_SUCCEEDED(rc)) {
            rc = appletStorageWrite(&storage, 0, &launch, sizeof(launch));
            if (R_SUCCEEDED(rc)) rc = appletRequestLaunchApplication(CORKDECK_TITLE_ID, &storage);
            else appletStorageClose(&storage);
        }
    }
    if (R_SUCCEEDED(rc)) {
        while (appletMainLoop()) eventWait(appletGetMessageEvent(), UINT64_MAX);
        return 0;
    }
    consoleInit(NULL);
    printf("Miyako Tsukiyomi NS launcher\n\nCould not start the Wine compatibility layer.\nError: 0x%X\n\nInstall:\n  switch/wine/wine-nx-runtime.nro\n  switch/wine/launcher-library-v2.ini\n  switch/wine/drive_c/Games/Miyako/MiyakoZH.exe\n\nPress A/B/+ to return.\n", rc);
    wait_for_exit();
    consoleExit(NULL);
    return 0;
}
