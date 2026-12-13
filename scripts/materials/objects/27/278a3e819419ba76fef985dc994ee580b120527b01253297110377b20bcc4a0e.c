#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <string.h>

typedef DWORD (WINAPI *GetFileVersionInfoSizeA_fn)(LPCSTR, LPDWORD);

static int create_canvas(HDC *dc, HBITMAP *bitmap, void **pixels) {
    BITMAPINFO info;
    ZeroMemory(&info, sizeof(info));
    info.bmiHeader.biSize = sizeof(info.bmiHeader);
    info.bmiHeader.biWidth = 64;
    info.bmiHeader.biHeight = -64;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    info.bmiHeader.biCompression = BI_RGB;
    *dc = CreateCompatibleDC(NULL);
    if (!*dc) return 0;
    *bitmap = CreateDIBSection(*dc, &info, DIB_RGB_COLORS, pixels, NULL, 0);
    if (!*bitmap || !*pixels) return 0;
    SelectObject(*dc, *bitmap);
    return 1;
}

int main(void) {
    HMODULE hook = LoadLibraryW(L"version.dll");
    if (!hook) {
        fprintf(stderr, "local version.dll did not load: %lu\n", GetLastError());
        return 1;
    }
    GetFileVersionInfoSizeA_fn version_size = (GetFileVersionInfoSizeA_fn)GetProcAddress(hook, "GetFileVersionInfoSizeA");
    DWORD handle = 0;
    if (!version_size || !version_size("${PTP_INPUT_D297246B3E}", &handle)) {
        fprintf(stderr, "version.dll did not forward to the system API\n");
        return 2;
    }

    FILE *map = fopen("clepsydra_zh_map.txt", "rt");
    unsigned int private_codepoint = 0;
    unsigned int target_codepoint = 0;
    if (!map) {
        fprintf(stderr, "translation map could not be read\n");
        return 3;
    }
    while (fscanf(map, "%x %x", &private_codepoint, &target_codepoint) == 2) {
        if (target_codepoint == 0x8FD9) break;
    }
    fclose(map);
    if (target_codepoint != 0x8FD9) {
        fprintf(stderr, "the known missing-glyph mapping for U+8FD9 was not found\n");
        return 3;
    }
    WCHAR private_char = (WCHAR)private_codepoint;
    WCHAR target_char = (WCHAR)target_codepoint;
    char encoded[8];
    int encoded_length = WideCharToMultiByte(932, 0, &private_char, 1, encoded, sizeof(encoded), NULL, NULL);
    if (encoded_length != 2) {
        fprintf(stderr, "CP932 private-use encoding failed\n");
        return 4;
    }

    HDC expected_dc, actual_dc;
    HBITMAP expected_bitmap, actual_bitmap;
    void *expected_pixels, *actual_pixels;
    if (!create_canvas(&expected_dc, &expected_bitmap, &expected_pixels)
        || !create_canvas(&actual_dc, &actual_bitmap, &actual_pixels)) {
        fprintf(stderr, "offscreen GDI canvas creation failed\n");
        return 5;
    }
    HFONT primary_font = CreateFontW(30, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, SYMBOL_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"Wingdings");
    HFONT fallback_font = CreateFontW(30, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, GB2312_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"");
    if (!primary_font || !fallback_font) {
        fprintf(stderr, "font creation failed\n");
        return 6;
    }
    SelectObject(expected_dc, fallback_font);
    SelectObject(actual_dc, primary_font);
    SetBkMode(expected_dc, TRANSPARENT);
    SetBkMode(actual_dc, TRANSPARENT);
    SetTextColor(expected_dc, RGB(255, 255, 255));
    SetTextColor(actual_dc, RGB(255, 255, 255));
    ZeroMemory(expected_pixels, 64 * 64 * 4);
    ZeroMemory(actual_pixels, 64 * 64 * 4);
    if (!TextOutW(expected_dc, 3, 3, &target_char, 1)
        || !TextOutA(actual_dc, 3, 3, encoded, encoded_length)) {
        fprintf(stderr, "GDI text drawing failed\n");
        return 7;
    }
    if (memcmp(expected_pixels, actual_pixels, 64 * 64 * 4) != 0) {
        fprintf(stderr, "ANSI hook output differs from its mapped Unicode glyph\n");
        return 8;
    }
    const char default_name_cp932[] = { (char)0x83, (char)0x43, (char)0x83, (char)0x94 };
    const WCHAR default_name_target[] = { 0x4F0A, 0x8299 };
    ZeroMemory(expected_pixels, 64 * 64 * 4);
    ZeroMemory(actual_pixels, 64 * 64 * 4);
    if (!TextOutW(expected_dc, 3, 3, default_name_target, 2)
        || !TextOutA(actual_dc, 3, 3, default_name_cp932, sizeof(default_name_cp932))) {
        fprintf(stderr, "name mapping draw failed\n");
        return 9;
    }
    if (memcmp(expected_pixels, actual_pixels, 64 * 64 * 4) != 0) {
        fprintf(stderr, "default protagonist name was not mapped to Unicode\n");
        return 10;
    }
    SelectObject(actual_dc, fallback_font);
    ZeroMemory(expected_pixels, 64 * 64 * 4);
    ZeroMemory(actual_pixels, 64 * 64 * 4);
    if (!TextOutW(expected_dc, 3, 3, &target_char, 1)
        || !TextOutA(actual_dc, 3, 3, encoded, encoded_length)) {
        fprintf(stderr, "supported-glyph draw failed\n");
        return 11;
    }
    if (memcmp(expected_pixels, actual_pixels, 64 * 64 * 4) != 0) {
        fprintf(stderr, "the active font was changed despite supporting the mapped glyph\n");
        return 12;
    }
    printf("hook, version forwarding, missing-glyph fallback, name mapping and supported-font preservation PASS\n");
    return 0;
}
