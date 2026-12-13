#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>

typedef DWORD (WINAPI *GetFileVersionInfoSizeA_fn)(LPCSTR, LPDWORD);
typedef BOOL (WINAPI *GetFileVersionInfoA_fn)(LPCSTR, DWORD, DWORD, LPVOID);
typedef BOOL (WINAPI *VerQueryValueA_fn)(LPCVOID, LPCSTR, LPVOID *, PUINT);
typedef HFONT (WINAPI *CreateFontIndirectA_fn)(const LOGFONTA *);
typedef BOOL (WINAPI *TextOutA_fn)(HDC, int, int, LPCSTR, int);
typedef BOOL (WINAPI *ExtTextOutA_fn)(HDC, int, int, UINT, const RECT *, LPCSTR, UINT, const INT *);
typedef int (WINAPI *DrawTextA_fn)(HDC, LPCSTR, int, LPRECT, UINT);
typedef LONG (WINAPI *TabbedTextOutA_fn)(HDC, int, int, LPCSTR, int, int, const INT *, int);
typedef BOOL (WINAPI *SetWindowTextA_fn)(HWND, LPCSTR);
typedef BOOL (WINAPI *SetDlgItemTextA_fn)(HWND, int, LPCSTR);
typedef LRESULT (WINAPI *SendMessageA_fn)(HWND, UINT, WPARAM, LPARAM);
typedef BOOL (WINAPI *GrayStringA_fn)(HDC, HBRUSH, GRAYSTRINGPROC, LPARAM, int, int, int, int, int);

static HMODULE module_handle;
static HMODULE system_version;
static volatile LONG initialized;
static volatile LONG initializing;
static volatile LONG private_font_state;
static wchar_t translated_chars[65536];

typedef struct {
    WCHAR source[64];
    UINT source_length;
    WCHAR target[64];
    UINT target_length;
} ExactTextMapping;

static ExactTextMapping exact_text_mappings[64];
static UINT exact_text_mapping_count;

static TextOutA_fn real_TextOutA;
static CreateFontIndirectA_fn real_CreateFontIndirectA;
static ExtTextOutA_fn real_ExtTextOutA;
static DrawTextA_fn real_DrawTextA;
static TabbedTextOutA_fn real_TabbedTextOutA;
static SetWindowTextA_fn real_SetWindowTextA;
static SetDlgItemTextA_fn real_SetDlgItemTextA;
static SendMessageA_fn real_SendMessageA;
static GrayStringA_fn real_GrayStringA;

static BOOL WINAPI HookTextOutA(HDC, int, int, LPCSTR, int);
static HFONT WINAPI HookCreateFontIndirectA(const LOGFONTA *);
static BOOL WINAPI HookExtTextOutA(HDC, int, int, UINT, const RECT *, LPCSTR, UINT, const INT *);
static int WINAPI HookDrawTextA(HDC, LPCSTR, int, LPRECT, UINT);
static LONG WINAPI HookTabbedTextOutA(HDC, int, int, LPCSTR, int, int, const INT *, int);
static BOOL WINAPI HookSetWindowTextA(HWND, LPCSTR);
static BOOL WINAPI HookSetDlgItemTextA(HWND, int, LPCSTR);
static LRESULT WINAPI HookSendMessageA(HWND, UINT, WPARAM, LPARAM);
static BOOL WINAPI HookGrayStringA(HDC, HBRUSH, GRAYSTRINGPROC, LPARAM, int, int, int, int, int);

#ifdef KURE_FONT_PROBE
static volatile LONG font_probe_logged;

static void probe_font(HDC dc) {
    if (InterlockedCompareExchange(&font_probe_logged, 1, 0)) return;
    HFONT font = (HFONT)GetCurrentObject(dc, OBJ_FONT);
    LOGFONTW logfont;
    if (!font || GetObjectW(font, sizeof(logfont), &logfont) != sizeof(logfont)) return;
    char face[LF_FACESIZE * 4];
    int face_length = WideCharToMultiByte(CP_UTF8, 0, logfont.lfFaceName, -1, face, sizeof(face), NULL, NULL);
    if (face_length <= 0) return;
    HANDLE file = CreateFileW(L"kure_font_probe.log", FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) return;
    char line[256];
    int line_length = snprintf(line, sizeof(line), "face=%s height=%ld width=%ld weight=%ld charset=%u\r\n", face, logfont.lfHeight, logfont.lfWidth, logfont.lfWeight, logfont.lfCharSet);
    DWORD written;
    if (line_length > 0 && line_length < sizeof(line)) WriteFile(file, line, (DWORD)line_length, &written, NULL);
    CloseHandle(file);
}
#endif

static const char *hook_names[] = {
    "CreateFontIndirectA", "TextOutA", "ExtTextOutA", "DrawTextA", "TabbedTextOutA",
    "SetWindowTextA", "SetDlgItemTextA", "SendMessageA", "GrayStringA"
};
static void *hook_functions[] = {
    (void *)HookCreateFontIndirectA, (void *)HookTextOutA, (void *)HookExtTextOutA, (void *)HookDrawTextA, (void *)HookTabbedTextOutA,
    (void *)HookSetWindowTextA, (void *)HookSetDlgItemTextA, (void *)HookSendMessageA, (void *)HookGrayStringA
};

static void load_character_map(void) {
    wchar_t path[MAX_PATH];
    DWORD length = GetModuleFileNameW(module_handle, path, MAX_PATH);
    if (!length || length >= MAX_PATH - 28) return;
    wchar_t *slash = wcsrchr(path, L'\\');
    if (!slash) return;
    wcscpy(slash + 1, L"clepsydra_zh_map.txt");
    FILE *file = _wfopen(path, L"rt");
    if (!file) return;
    unsigned int source, target;
    while (fwscanf(file, L"%4x %4x", &source, &target) == 2) {
        if (source <= 0xFFFF && target <= 0xFFFF) translated_chars[source] = (wchar_t)target;
    }
    fclose(file);
}

static void load_exact_text_map(void) {
    wchar_t path[MAX_PATH];
    DWORD length = GetModuleFileNameW(module_handle, path, MAX_PATH);
    if (!length || length >= MAX_PATH - 30) return;
    wchar_t *slash = wcsrchr(path, L'\\');
    if (!slash) return;
    wcscpy(slash + 1, L"clepsydra_zh_names.txt");
    FILE *file = _wfopen(path, L"rt");
    if (!file) return;
    char line[2048];
    while (exact_text_mapping_count < 64 && fgets(line, sizeof(line), file)) {
        char source_hex[256];
        char target_hex[1024];
        if (sscanf(line, "%255s %1023s", source_hex, target_hex) != 2) continue;
        size_t hex_length = strlen(source_hex);
        if (!hex_length || (hex_length & 1) || hex_length > 128) continue;
        BYTE source_bytes[64];
        BOOL valid = TRUE;
        for (size_t i = 0; i < hex_length / 2; ++i) {
            unsigned int value;
            if (sscanf(source_hex + i * 2, "%2x", &value) != 1 || value > 0xFF) {
                valid = FALSE;
                break;
            }
            source_bytes[i] = (BYTE)value;
        }
        ExactTextMapping *mapping = &exact_text_mappings[exact_text_mapping_count];
        if (!valid || MultiByteToWideChar(932, 0, (LPCSTR)source_bytes, (int)(hex_length / 2), mapping->source, 64) <= 0) continue;
        int source_length = MultiByteToWideChar(932, 0, (LPCSTR)source_bytes, (int)(hex_length / 2), mapping->source, 64);
        if (source_length <= 0 || source_length > 64) continue;

        UINT target_length = 0;
        char *cursor = target_hex;
        while (*cursor && target_length < 64) {
            unsigned int value;
            if (sscanf(cursor, "%4x", &value) != 1 || value > 0xFFFF) break;
            mapping->target[target_length++] = (WCHAR)value;
            char *comma = strchr(cursor, ',');
            if (!comma) {
                cursor += strlen(cursor);
                break;
            }
            cursor = comma + 1;
        }
        if (!target_length || *cursor) continue;
        mapping->source_length = (UINT)source_length;
        mapping->target_length = target_length;
        ++exact_text_mapping_count;
    }
    fclose(file);
}

static void *find_original(HMODULE library, const char *name) {
    return library ? (void *)GetProcAddress(library, name) : NULL;
}

static void patch_module_imports(HMODULE module) {
    if (!module) return;
    BYTE *base = (BYTE *)module;
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return;
    IMAGE_NT_HEADERS32 *nt = (IMAGE_NT_HEADERS32 *)(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE || nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC) return;
    IMAGE_DATA_DIRECTORY imports = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!imports.VirtualAddress) return;

    IMAGE_IMPORT_DESCRIPTOR *descriptor = (IMAGE_IMPORT_DESCRIPTOR *)(base + imports.VirtualAddress);
    for (; descriptor->Name; ++descriptor) {
        IMAGE_THUNK_DATA32 *lookup = (IMAGE_THUNK_DATA32 *)(base + (descriptor->OriginalFirstThunk ? descriptor->OriginalFirstThunk : descriptor->FirstThunk));
        IMAGE_THUNK_DATA32 *address = (IMAGE_THUNK_DATA32 *)(base + descriptor->FirstThunk);
        for (; lookup->u1.AddressOfData; ++lookup, ++address) {
            if (IMAGE_SNAP_BY_ORDINAL32(lookup->u1.Ordinal)) continue;
            IMAGE_IMPORT_BY_NAME *imported = (IMAGE_IMPORT_BY_NAME *)(base + lookup->u1.AddressOfData);
            for (unsigned int i = 0; i < sizeof(hook_names) / sizeof(hook_names[0]); ++i) {
                if (lstrcmpiA((LPCSTR)imported->Name, hook_names[i]) != 0) continue;
                DWORD protection;
                if (VirtualProtect(&address->u1.Function, sizeof(DWORD), PAGE_READWRITE, &protection)) {
                    address->u1.Function = (DWORD)(uintptr_t)hook_functions[i];
                    VirtualProtect(&address->u1.Function, sizeof(DWORD), protection, &protection);
                }
                break;
            }
        }
    }
}

static void initialize_hooks(void) {
    if (InterlockedCompareExchange(&initialized, 1, 1)) return;
    if (InterlockedCompareExchange(&initializing, 1, 0)) return;

    HMODULE gdi = GetModuleHandleW(L"gdi32.dll");
    HMODULE user = GetModuleHandleW(L"user32.dll");
    real_CreateFontIndirectA = (CreateFontIndirectA_fn)find_original(gdi, "CreateFontIndirectA");
    real_TextOutA = (TextOutA_fn)find_original(gdi, "TextOutA");
    real_ExtTextOutA = (ExtTextOutA_fn)find_original(gdi, "ExtTextOutA");
    real_DrawTextA = (DrawTextA_fn)find_original(user, "DrawTextA");
    real_TabbedTextOutA = (TabbedTextOutA_fn)find_original(user, "TabbedTextOutA");
    real_SetWindowTextA = (SetWindowTextA_fn)find_original(user, "SetWindowTextA");
    real_SetDlgItemTextA = (SetDlgItemTextA_fn)find_original(user, "SetDlgItemTextA");
    real_SendMessageA = (SendMessageA_fn)find_original(user, "SendMessageA");
    real_GrayStringA = (GrayStringA_fn)find_original(user, "GrayStringA");
    load_character_map();
    load_exact_text_map();
    patch_module_imports(GetModuleHandleW(NULL));
    InterlockedExchange(&initialized, 1);
    InterlockedExchange(&initializing, 0);
}

static void load_private_font(void) {
    if (InterlockedCompareExchange(&private_font_state, 1, 0)) return;
    wchar_t path[MAX_PATH];
    DWORD length = GetModuleFileNameW(module_handle, path, MAX_PATH);
    if (!length || length >= MAX_PATH - 32) {
        InterlockedExchange(&private_font_state, 0);
        return;
    }
    wchar_t *slash = wcsrchr(path, L'\\');
    if (!slash) {
        InterlockedExchange(&private_font_state, 0);
        return;
    }
    wcscpy(slash + 1, L"kure_ms_gothic.ttf");
    int added = AddFontResourceExW(path, FR_PRIVATE, NULL);
    InterlockedExchange(&private_font_state, added ? 2 : 0);
}

static WCHAR *convert_932(LPCSTR source, int count, int *wide_count, BOOL *mapped_text) {
    if (!source) return NULL;
    if (mapped_text) *mapped_text = FALSE;
    int byte_count = count < 0 ? lstrlenA(source) : count;
    int size = MultiByteToWideChar(932, 0, source, byte_count, NULL, 0);
    if (!size && byte_count) return NULL;
    WCHAR *result = (WCHAR *)HeapAlloc(GetProcessHeap(), 0, ((SIZE_T)size + 65) * sizeof(WCHAR));
    if (!result) return NULL;
    if (size && !MultiByteToWideChar(932, 0, source, byte_count, result, size)) {
        HeapFree(GetProcessHeap(), 0, result);
        return NULL;
    }
    for (UINT mapping_index = 0; mapping_index < exact_text_mapping_count; ++mapping_index) {
        ExactTextMapping *mapping = &exact_text_mappings[mapping_index];
        if ((UINT)size == mapping->source_length && memcmp(result, mapping->source, (size_t)size * sizeof(WCHAR)) == 0) {
            memcpy(result, mapping->target, (size_t)mapping->target_length * sizeof(WCHAR));
            size = (int)mapping->target_length;
            if (mapped_text) *mapped_text = TRUE;
            break;
        }
    }
    for (int i = 0; i < size; ++i) {
        if (translated_chars[result[i]]) {
            result[i] = translated_chars[result[i]];
            if (mapped_text) *mapped_text = TRUE;
        }
    }
    result[size] = L'\0';
    *wide_count = size;
    return result;
}

static BOOL text_has_missing_glyphs(HDC dc, LPCWSTR text, int count) {
    if (!text || count <= 0) return FALSE;
    WORD *glyph_indices = (WORD *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)count * sizeof(WORD));
    if (!glyph_indices) return TRUE;
    DWORD mapped_count = GetGlyphIndicesW(dc, text, count, glyph_indices, GGI_MARK_NONEXISTING_GLYPHS);
    BOOL missing = mapped_count == GDI_ERROR;
    for (int index = 0; !missing && index < count; ++index) {
        if (glyph_indices[index] == 0xFFFF) missing = TRUE;
    }
    HeapFree(GetProcessHeap(), 0, glyph_indices);
    return missing;
}

static HFONT select_translated_font(HDC dc, BOOL mapped_text, LPCWSTR text, int count, HFONT *temporary_font) {
    *temporary_font = NULL;
    if (!mapped_text || !text_has_missing_glyphs(dc, text, count)) return NULL;
    HFONT current_font = (HFONT)GetCurrentObject(dc, OBJ_FONT);
    LOGFONTW logfont;
    if (!current_font || GetObjectW(current_font, sizeof(logfont), &logfont) != sizeof(logfont)) return NULL;
    logfont.lfCharSet = GB2312_CHARSET;
    logfont.lfFaceName[0] = L'\0';
    *temporary_font = CreateFontIndirectW(&logfont);
    if (!*temporary_font) return NULL;
    HGDIOBJ previous_font = SelectObject(dc, *temporary_font);
    if (!previous_font || previous_font == HGDI_ERROR) {
        DeleteObject(*temporary_font);
        *temporary_font = NULL;
        return NULL;
    }
    return (HFONT)previous_font;
}

static void restore_translated_font(HDC dc, HFONT current_font, HFONT temporary_font) {
    if (!temporary_font) return;
    if (current_font) SelectObject(dc, current_font);
    DeleteObject(temporary_font);
}

HFONT WINAPI HookCreateFontIndirectA(const LOGFONTA *logfont) {
    initialize_hooks();
    load_private_font();
    return real_CreateFontIndirectA ? real_CreateFontIndirectA(logfont) : NULL;
}

BOOL WINAPI HookTextOutA(HDC dc, int x, int y, LPCSTR text, int count) {
    initialize_hooks();
#ifdef KURE_FONT_PROBE
    probe_font(dc);
#endif
    if (!real_TextOutA) return FALSE;
    int wide_count = 0;
    BOOL mapped_text = FALSE;
    WCHAR *wide = convert_932(text, count, &wide_count, &mapped_text);
    if (!wide) return real_TextOutA(dc, x, y, text, count);
    HFONT temporary_font = NULL;
    HFONT current_font = select_translated_font(dc, mapped_text, wide, wide_count, &temporary_font);
    BOOL result = TextOutW(dc, x, y, wide, wide_count);
    restore_translated_font(dc, current_font, temporary_font);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

BOOL WINAPI HookExtTextOutA(HDC dc, int x, int y, UINT options, const RECT *rect, LPCSTR text, UINT count, const INT *spacing) {
    initialize_hooks();
#ifdef KURE_FONT_PROBE
    probe_font(dc);
#endif
    if (!real_ExtTextOutA) return FALSE;
    if (options & ETO_GLYPH_INDEX) return real_ExtTextOutA(dc, x, y, options, rect, text, count, spacing);
    int wide_count = 0;
    BOOL mapped_text = FALSE;
    WCHAR *wide = convert_932(text, (int)count, &wide_count, &mapped_text);
    if (!wide) return real_ExtTextOutA(dc, x, y, options, rect, text, count, spacing);
    HFONT temporary_font = NULL;
    HFONT current_font = select_translated_font(dc, mapped_text, wide, wide_count, &temporary_font);
    BOOL result = ExtTextOutW(dc, x, y, options, rect, wide, (UINT)wide_count, spacing);
    restore_translated_font(dc, current_font, temporary_font);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

int WINAPI HookDrawTextA(HDC dc, LPCSTR text, int count, LPRECT rect, UINT format) {
    initialize_hooks();
#ifdef KURE_FONT_PROBE
    probe_font(dc);
#endif
    if (!real_DrawTextA) return 0;
    int wide_count = 0;
    BOOL mapped_text = FALSE;
    WCHAR *wide = convert_932(text, count, &wide_count, &mapped_text);
    if (!wide) return real_DrawTextA(dc, text, count, rect, format);
    HFONT temporary_font = NULL;
    HFONT current_font = select_translated_font(dc, mapped_text, wide, wide_count, &temporary_font);
    int result = DrawTextW(dc, wide, wide_count, rect, format & ~DT_MODIFYSTRING);
    restore_translated_font(dc, current_font, temporary_font);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

LONG WINAPI HookTabbedTextOutA(HDC dc, int x, int y, LPCSTR text, int count, int tab_count, const INT *tab_stops, int tab_origin) {
    initialize_hooks();
#ifdef KURE_FONT_PROBE
    probe_font(dc);
#endif
    if (!real_TabbedTextOutA) return 0;
    int wide_count = 0;
    BOOL mapped_text = FALSE;
    WCHAR *wide = convert_932(text, count, &wide_count, &mapped_text);
    if (!wide) return real_TabbedTextOutA(dc, x, y, text, count, tab_count, tab_stops, tab_origin);
    HFONT temporary_font = NULL;
    HFONT current_font = select_translated_font(dc, mapped_text, wide, wide_count, &temporary_font);
    LONG result = TabbedTextOutW(dc, x, y, wide, wide_count, tab_count, tab_stops, tab_origin);
    restore_translated_font(dc, current_font, temporary_font);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

BOOL WINAPI HookSetWindowTextA(HWND window, LPCSTR text) {
    initialize_hooks();
    if (!real_SetWindowTextA) return FALSE;
    int wide_count = 0;
    WCHAR *wide = convert_932(text, -1, &wide_count, NULL);
    if (!wide) return real_SetWindowTextA(window, text);
    BOOL result = SetWindowTextW(window, wide);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

BOOL WINAPI HookSetDlgItemTextA(HWND dialog, int identifier, LPCSTR text) {
    initialize_hooks();
    if (!real_SetDlgItemTextA) return FALSE;
    int wide_count = 0;
    WCHAR *wide = convert_932(text, -1, &wide_count, NULL);
    if (!wide) return real_SetDlgItemTextA(dialog, identifier, text);
    BOOL result = SetDlgItemTextW(dialog, identifier, wide);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

LRESULT WINAPI HookSendMessageA(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    initialize_hooks();
    if (!real_SendMessageA) return 0;
    if (message != WM_SETTEXT || !lparam) return real_SendMessageA(window, message, wparam, lparam);
    int wide_count = 0;
    WCHAR *wide = convert_932((LPCSTR)lparam, -1, &wide_count, NULL);
    if (!wide) return real_SendMessageA(window, message, wparam, lparam);
    LRESULT result = SendMessageW(window, WM_SETTEXT, wparam, (LPARAM)wide);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

BOOL WINAPI HookGrayStringA(HDC dc, HBRUSH brush, GRAYSTRINGPROC callback, LPARAM data, int count, int x, int y, int width, int height) {
    initialize_hooks();
#ifdef KURE_FONT_PROBE
    probe_font(dc);
#endif
    if (!real_GrayStringA) return FALSE;
    if (callback || !data) return real_GrayStringA(dc, brush, callback, data, count, x, y, width, height);
    int wide_count = 0;
    BOOL mapped_text = FALSE;
    WCHAR *wide = convert_932((LPCSTR)data, count, &wide_count, &mapped_text);
    if (!wide) return real_GrayStringA(dc, brush, callback, data, count, x, y, width, height);
    HFONT temporary_font = NULL;
    HFONT current_font = select_translated_font(dc, mapped_text, wide, wide_count, &temporary_font);
    BOOL result = GrayStringW(dc, brush, NULL, (LPARAM)wide, wide_count, x, y, width, height);
    restore_translated_font(dc, current_font, temporary_font);
    HeapFree(GetProcessHeap(), 0, wide);
    return result;
}

static HMODULE get_system_version(void) {
    if (system_version) return system_version;
    wchar_t path[MAX_PATH];
    UINT length = GetSystemDirectoryW(path, MAX_PATH);
    if (!length || length >= MAX_PATH - 13) return NULL;
    wcscat(path, L"\\version.dll");
    system_version = LoadLibraryW(path);
    return system_version;
}

__declspec(dllexport) DWORD WINAPI GetFileVersionInfoSizeA(LPCSTR filename, LPDWORD handle) {
    initialize_hooks();
    patch_module_imports(GetModuleHandleW(NULL));
    HMODULE library = get_system_version();
    GetFileVersionInfoSizeA_fn function = (GetFileVersionInfoSizeA_fn)find_original(library, "GetFileVersionInfoSizeA");
    return function ? function(filename, handle) : 0;
}

__declspec(dllexport) BOOL WINAPI GetFileVersionInfoA(LPCSTR filename, DWORD handle, DWORD length, LPVOID data) {
    initialize_hooks();
    patch_module_imports(GetModuleHandleW(NULL));
    HMODULE library = get_system_version();
    GetFileVersionInfoA_fn function = (GetFileVersionInfoA_fn)find_original(library, "GetFileVersionInfoA");
    return function ? function(filename, handle, length, data) : FALSE;
}

__declspec(dllexport) BOOL WINAPI VerQueryValueA(LPCVOID data, LPCSTR sub_block, LPVOID *buffer, PUINT length) {
    initialize_hooks();
    patch_module_imports(GetModuleHandleW(NULL));
    HMODULE library = get_system_version();
    VerQueryValueA_fn function = (VerQueryValueA_fn)find_original(library, "VerQueryValueA");
    return function ? function(data, sub_block, buffer, length) : FALSE;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        module_handle = instance;
        DisableThreadLibraryCalls(instance);
        initialize_hooks();
    }
    return TRUE;
}
