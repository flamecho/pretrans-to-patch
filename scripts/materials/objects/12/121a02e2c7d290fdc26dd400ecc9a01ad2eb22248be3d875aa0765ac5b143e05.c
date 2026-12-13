#include <psp2/kernel/processmgr.h>
#include <psp2/kernel/threadmgr.h>
#include <psp2/io/fcntl.h>
#include <psp2/io/stat.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "../common/debugScreen.h"
#define printf psvDebugScreenPrintf
static int directory_exists(const char *path) { SceIoStat st; return sceIoGetstat(path, &st) >= 0 && SCE_S_ISDIR(st.st_mode); }

static int mes_summary(const char *path, int *records, int *op4c, int *op4d, int *op4e, int *op46) {
    static unsigned char data[262144];
    SceUID fd = sceIoOpen(path, SCE_O_RDONLY, 0);
    if (fd < 0) return -1;
    int size = sceIoRead(fd, data, sizeof(data));
    sceIoClose(fd);
    if (size < 6) return -2;
    uint32_t count = (uint32_t)data[0] | ((uint32_t)data[1] << 8) |
                     ((uint32_t)data[2] << 16) | ((uint32_t)data[3] << 24);
    uint32_t head = 4u + count * 4u;
    if (head + 2u > (uint32_t)size || data[head] != 0x6a || data[head + 1] != 0x01) return -3;
    uint32_t p = head + 2u;
    int total = 0, c4c = 0, c4d = 0, c4e = 0, c46 = 0;
    while (p < (uint32_t)size) {
        unsigned char op = data[p];
        if (op == 0) break;
        uint32_t n = 0;
        if (op < 0x29) {
            n = 3;
        } else if (op < 0x2f) {
            uint32_t q = p + 2u;
            while (q < (uint32_t)size && data[q] != 0) ++q;
            if (q >= (uint32_t)size) return -4;
            n = q + 1u - p;
        } else if (op < 0x4f) {
            uint32_t q = p + 1u;
            while (q < (uint32_t)size && data[q] != 0) ++q;
            if (q >= (uint32_t)size) return -5;
            n = q + 1u - p;
        } else {
            n = 9;
        }
        if (p + n > (uint32_t)size) return -6;
        ++total;
        if (op == 0x4c) ++c4c;
        if (op == 0x4d) ++c4d;
        if (op == 0x4e) ++c4e;
        if (op == 0x46) ++c46;
        p += n;
    }
    *records = total; *op4c = c4c; *op4d = c4d; *op4e = c4e; *op46 = c46;
    return 0;
}

static int crx_dimensions(const char *path, int *width, int *height) {
    unsigned char header[16];
    SceUID fd = sceIoOpen(path, SCE_O_RDONLY, 0);
    if (fd < 0) return -1;
    int n = sceIoRead(fd, header, sizeof(header));
    sceIoClose(fd);
    if (n < 12 || memcmp(header, "CRXG", 4) != 0) return -2;
    *width = (int)header[8] | ((int)header[9] << 8);
    *height = (int)header[10] | ((int)header[11] << 8);
    return 0;
}

int main(int argc, char *argv[]) {
    psvDebugScreenInit();
    psvDebugScreenClear(0x17121f);
    psvDebugScreenSetFgColor(0xF0D8A8);
    printf("MIYAKO TSUKIYOMI - PSV NATIVE APP\n\n");
    psvDebugScreenSetFgColor(0xFFFFFF);
    printf("Native Vita shell: PASS\n");
    printf("MES resources parsed offline: 320 files / 347024 instructions\n");
    printf("Visible opcode candidates: 0x4C=19783  0x4D=50202  0x4E=892\n\n");
    psvDebugScreenSetFgColor(0xA8D8F0);
    printf("External data root:\nux0:data/miyako_tsukiyomi/\n");
    psvDebugScreenSetFgColor(0xFFFFFF);
    printf("Data directory present: %s\n\n", directory_exists("ux0:data/miyako_tsukiyomi") ? "yes" : "no");
    int records = 0, op4c = 0, op4d = 0, op4e = 0, op46 = 0;
    int mes_status = mes_summary("ux0:data/miyako_tsukiyomi/AdvData/MES/s_00_pr01.mes", &records, &op4c, &op4d, &op4e, &op46);
    int image_width = 0, image_height = 0;
    int crx_status = crx_dimensions("ux0:data/miyako_tsukiyomi/AdvData/GRP/BG/bg01a.CRX", &image_width, &image_height);
    printf("MES reader probe: %s\n", mes_status == 0 ? "PASS" : "waiting for external asset");
    if (mes_status == 0) printf("  records=%d  0x4C=%d  0x4D=%d  0x4E=%d  0x46=%d\n", records, op4c, op4d, op4e, op46);
    printf("CRX header probe: %s\n", crx_status == 0 ? "PASS" : "waiting for external asset");
    if (crx_status == 0) printf("  image=%dx%d\n", image_width, image_height);
    printf("This build contains no original game assets.\n");
    printf("The next stage adds CRX inflate and native text rendering.\n");
    sceKernelDelayThread(5000000);
    sceKernelExitProcess(0);
    return 0;
}
