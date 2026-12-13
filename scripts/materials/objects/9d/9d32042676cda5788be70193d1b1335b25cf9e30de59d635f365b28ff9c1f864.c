#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <string.h>
#include <wchar.h>

typedef BOOL (WINAPI *TextOutAFn)(HDC, int, int, LPCSTR, int);
typedef HFONT (WINAPI *CreateFontAFn)(int, int, int, int, int, DWORD, DWORD, DWORD,
                                     DWORD, DWORD, DWORD, DWORD, DWORD, LPCSTR);

static HMODULE module_handle;
static TextOutAFn original_text_out_a;
static CreateFontAFn original_create_font_a;
static const char font_face[] = "Souten Native CJK";
static LOGFONTA source_font_cache[16];
static HFONT private_font_cache[16];
static DWORD private_font_cache_count;

static HFONT WINAPI create_font_a_hook(int height, int width, int escapement, int orientation,
                                       int weight, DWORD italic, DWORD underline, DWORD strikeout,
                                       DWORD charset, DWORD output_precision, DWORD clip_precision,
                                       DWORD quality, DWORD pitch_and_family, LPCSTR source_face)
{
    (void)source_face;
    return original_create_font_a(height, width, escapement, orientation, weight,
                                  italic, underline, strikeout, charset, output_precision,
                                  clip_precision, quality, pitch_and_family, font_face);
}

static HFONT get_private_font(const LOGFONTA *source, BOOL *cached)
{
    LOGFONTA replacement_font = *source;
    DWORD index;

    for (index = 0; index < private_font_cache_count; index++) {
        if (memcmp(source, &source_font_cache[index], sizeof(*source)) == 0) {
            *cached = TRUE;
            return private_font_cache[index];
        }
    }

    lstrcpynA(replacement_font.lfFaceName, font_face, LF_FACESIZE);
    {
        HFONT replacement = CreateFontIndirectA(&replacement_font);
        if (replacement && private_font_cache_count < 16) {
            source_font_cache[private_font_cache_count] = *source;
            private_font_cache[private_font_cache_count] = replacement;
            private_font_cache_count++;
            *cached = TRUE;
        } else {
            *cached = FALSE;
        }
        return replacement;
    }
}

static BOOL WINAPI text_out_a_hook(HDC dc, int x, int y, LPCSTR text, int count)
{
    HFONT replacement = NULL;
    HGDIOBJ original_font = NULL;
    BOOL cached_font = FALSE;
    BOOL result;

    if (!text || count <= 0)
        return original_text_out_a(dc, x, y, text, count);

    {
        HGDIOBJ selected_font = GetCurrentObject(dc, OBJ_FONT);
        LOGFONTA font;
        if (selected_font && GetObjectA(selected_font, sizeof(font), &font) == sizeof(font)) {
            replacement = get_private_font(&font, &cached_font);
            if (replacement)
                original_font = SelectObject(dc, replacement);
        }
    }

    result = original_text_out_a(dc, x, y, text, count);
    if (replacement) {
        SelectObject(dc, original_font);
        if (!cached_font)
            DeleteObject(replacement);
    }
    return result;
}

static DWORD patch_gdi_imports(void)
{
    BYTE *image = (BYTE *)GetModuleHandleW(NULL);
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)image;
    IMAGE_NT_HEADERS32 *nt;
    IMAGE_IMPORT_DESCRIPTOR *descriptor;
    DWORD text_out_patched = 0;
    DWORD create_font_patched = 0;

    if (!image || dos->e_magic != IMAGE_DOS_SIGNATURE)
        return 0;
    nt = (IMAGE_NT_HEADERS32 *)(image + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE || nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC)
        return 0;
    if (!nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress)
        return 0;

    descriptor = (IMAGE_IMPORT_DESCRIPTOR *)(image +
        nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    for (; descriptor->Name; descriptor++) {
        const char *library = (const char *)(image + descriptor->Name);
        IMAGE_THUNK_DATA32 *names;
        IMAGE_THUNK_DATA32 *addresses;
        DWORD name_rva = descriptor->OriginalFirstThunk ? descriptor->OriginalFirstThunk : descriptor->FirstThunk;

        if (lstrcmpiA(library, "GDI32.dll") != 0)
            continue;
        names = (IMAGE_THUNK_DATA32 *)(image + name_rva);
        addresses = (IMAGE_THUNK_DATA32 *)(image + descriptor->FirstThunk);
        for (; names->u1.AddressOfData; names++, addresses++) {
            IMAGE_IMPORT_BY_NAME *import_name;
            DWORD old_protection;
            DWORD restore_protection;

            if (IMAGE_SNAP_BY_ORDINAL32(names->u1.Ordinal))
                continue;
            import_name = (IMAGE_IMPORT_BY_NAME *)(image + names->u1.AddressOfData);
            if (lstrcmpA((const char *)import_name->Name, "TextOutA") == 0) {
                if (!original_text_out_a)
                    original_text_out_a = (TextOutAFn)(uintptr_t)addresses->u1.Function;
                if (!VirtualProtect(&addresses->u1.Function, sizeof(addresses->u1.Function),
                                    PAGE_READWRITE, &old_protection))
                    return 0;
                addresses->u1.Function = (DWORD)(uintptr_t)text_out_a_hook;
                VirtualProtect(&addresses->u1.Function, sizeof(addresses->u1.Function),
                               old_protection, &restore_protection);
                text_out_patched++;
            } else if (lstrcmpA((const char *)import_name->Name, "CreateFontA") == 0) {
                if (!original_create_font_a)
                    original_create_font_a = (CreateFontAFn)(uintptr_t)addresses->u1.Function;
                if (!VirtualProtect(&addresses->u1.Function, sizeof(addresses->u1.Function),
                                    PAGE_READWRITE, &old_protection))
                    return 0;
                addresses->u1.Function = (DWORD)(uintptr_t)create_font_a_hook;
                VirtualProtect(&addresses->u1.Function, sizeof(addresses->u1.Function),
                               old_protection, &restore_protection);
                create_font_patched++;
            }
        }
    }
    return text_out_patched && create_font_patched;
}

static BOOL load_private_font(void)
{
    wchar_t module_path[MAX_PATH];
    wchar_t font_path[MAX_PATH];
    wchar_t *separator;
    size_t prefix_length;

    if (!GetModuleFileNameW(module_handle, module_path, MAX_PATH))
        return FALSE;
    separator = wcsrchr(module_path, L'\\');
    if (!separator)
        return FALSE;
    *separator = L'\0';
    prefix_length = wcslen(module_path);
    if (prefix_length + 1 + wcslen(L"fonts\\SoutenNativeCJK.otf") + 1 > MAX_PATH)
        return FALSE;
    wcscpy(font_path, module_path);
    wcscat(font_path, L"\\fonts\\SoutenNativeCJK.otf");
    if (!AddFontResourceExW(font_path, FR_PRIVATE, NULL))
        return FALSE;
    return TRUE;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        module_handle = instance;
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}

__declspec(dllexport) DWORD WINAPI NativePatchInit(LPVOID parameter)
{
    (void)parameter;
    if (!load_private_font())
        return 0;
    return patch_gdi_imports();
}
