#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <string.h>
#include <wchar.h>

static const WCHAR font_family[] = L"LXGW WenKai Natal";
static const WCHAR font_filename[] = L"Natalia-LXGW-WenKai.ttf";
static WCHAR font_path[MAX_PATH];
static BOOL hook_initialized;

typedef BOOL (WINAPI *DrawTextAProc)(HDC, LPCSTR, int, LPRECT, UINT);
typedef BOOL (WINAPI *ExtTextOutAProc)(HDC, int, int, UINT, const RECT *, LPCSTR, UINT, const INT *);
typedef BOOL (WINAPI *GetTextExtentPointAProc)(HDC, LPCSTR, int, LPSIZE);
typedef BOOL (WINAPI *GetTextExtentPoint32AProc)(HDC, LPCSTR, int, LPSIZE);
typedef BOOL (WINAPI *GetTextMetricsAProc)(HDC, LPTEXTMETRICA);

static DrawTextAProc original_draw_text_a;
static ExtTextOutAProc original_ext_text_out_a;
static GetTextExtentPointAProc original_get_text_extent_point_a;
static GetTextExtentPoint32AProc original_get_text_extent_point32_a;
static GetTextMetricsAProc original_get_text_metrics_a;

static int cp932_is_lead_byte(BYTE value)
{
    return (value >= 0x81 && value <= 0x9f) || (value >= 0xe0 && value <= 0xfc);
}

static int cp932_byte_count(LPCSTR input, int character_count)
{
    int byte_index = 0;
    int character_index = 0;

    if (!input || character_count < 0)
        return -1;

    while (character_index < character_count && input[byte_index])
    {
        BYTE current = (BYTE)input[byte_index];
        if (cp932_is_lead_byte(current))
        {
            if (!input[byte_index + 1])
                return -1;
            byte_index += 2;
        }
        else
        {
            byte_index += 1;
        }
        character_index += 1;
    }

    return byte_index;
}

static LPWSTR convert_cp932(LPCSTR input, int character_count, int *wide_count)
{
    int byte_count;
    int required;
    int written;
    int input_count;
    LPWSTR output;

    if (!input || !wide_count)
        return NULL;

    if (character_count < 0)
    {
        input_count = -1;
    }
    else
    {
        byte_count = cp932_byte_count(input, character_count);
        if (byte_count < 0)
            return NULL;
        input_count = byte_count;
    }

    required = MultiByteToWideChar(932, 0, input, input_count, NULL, 0);
    if (required <= 0)
        return NULL;

    output = (LPWSTR)LocalAlloc(LMEM_FIXED, (SIZE_T)required * sizeof(WCHAR));
    if (!output)
        return NULL;

    written = MultiByteToWideChar(932, 0, input, input_count, output, required);
    if (written <= 0)
    {
        LocalFree(output);
        return NULL;
    }

    *wide_count = character_count < 0 ? written - 1 : written;
    return output;
}

static HFONT WINAPI hook_create_font_a(
    int height,
    int width,
    int escapement,
    int orientation,
    int weight,
    DWORD italic,
    DWORD underline,
    DWORD strikeout,
    DWORD charset,
    DWORD output_precision,
    DWORD clip_precision,
    DWORD quality,
    DWORD pitch_and_family,
    LPCSTR face_name)
{
    return CreateFontW(
        height,
        width,
        escapement,
        orientation,
        weight,
        italic,
        underline,
        strikeout,
        DEFAULT_CHARSET,
        output_precision,
        clip_precision,
        quality,
        pitch_and_family,
        font_family);
}

static HFONT WINAPI hook_create_font_indirect_a(const LOGFONTA *input)
{
    LOGFONTW output;

    if (!input)
        return NULL;

    ZeroMemory(&output, sizeof(output));
    output.lfHeight = input->lfHeight;
    output.lfWidth = input->lfWidth;
    output.lfEscapement = input->lfEscapement;
    output.lfOrientation = input->lfOrientation;
    output.lfWeight = input->lfWeight;
    output.lfItalic = input->lfItalic;
    output.lfUnderline = input->lfUnderline;
    output.lfStrikeOut = input->lfStrikeOut;
    output.lfCharSet = DEFAULT_CHARSET;
    output.lfOutPrecision = input->lfOutPrecision;
    output.lfClipPrecision = input->lfClipPrecision;
    output.lfQuality = input->lfQuality;
    output.lfPitchAndFamily = input->lfPitchAndFamily;
    lstrcpynW(output.lfFaceName, font_family, LF_FACESIZE);
    return CreateFontIndirectW(&output);
}

static BOOL WINAPI hook_draw_text_a(HDC dc, LPCSTR input, int character_count, LPRECT rectangle, UINT format)
{
    int wide_count = 0;
    LPWSTR converted = convert_cp932(input, character_count, &wide_count);
    BOOL result;

    if (!converted)
        return original_draw_text_a(dc, input, character_count, rectangle, format);

    result = DrawTextW(dc, converted, character_count < 0 ? -1 : wide_count, rectangle, format);
    LocalFree(converted);
    return result;
}

static BOOL WINAPI hook_ext_text_out_a(
    HDC dc,
    int x_position,
    int y_position,
    UINT options,
    const RECT *rectangle,
    LPCSTR input,
    UINT character_count,
    const INT *spacing)
{
    int wide_count = 0;
    LPWSTR converted;
    BOOL result;

    if ((options & ETO_GLYPH_INDEX) || !input)
        return original_ext_text_out_a(dc, x_position, y_position, options, rectangle, input, character_count, spacing);

    converted = convert_cp932(input, (int)character_count, &wide_count);
    if (!converted)
        return original_ext_text_out_a(dc, x_position, y_position, options, rectangle, input, character_count, spacing);

    result = ExtTextOutW(dc, x_position, y_position, options, rectangle, converted, (UINT)wide_count, spacing);
    LocalFree(converted);
    return result;
}

static BOOL WINAPI hook_get_text_extent_point_a(HDC dc, LPCSTR input, int character_count, LPSIZE size)
{
    int wide_count = 0;
    LPWSTR converted = convert_cp932(input, character_count, &wide_count);
    BOOL result;

    if (!converted)
        return original_get_text_extent_point_a(dc, input, character_count, size);

    result = GetTextExtentPointW(dc, converted, wide_count, size);
    LocalFree(converted);
    return result;
}

static BOOL WINAPI hook_get_text_extent_point32_a(HDC dc, LPCSTR input, int character_count, LPSIZE size)
{
    int wide_count = 0;
    LPWSTR converted = convert_cp932(input, character_count, &wide_count);
    BOOL result;

    if (!converted)
        return original_get_text_extent_point32_a(dc, input, character_count, size);

    result = GetTextExtentPoint32W(dc, converted, wide_count, size);
    LocalFree(converted);
    return result;
}

static BOOL WINAPI hook_get_text_metrics_a(HDC dc, LPTEXTMETRICA output)
{
    TEXTMETRICW metrics;
    BOOL result;

    if (!output)
        return original_get_text_metrics_a(dc, output);

    result = GetTextMetricsW(dc, &metrics);
    if (!result)
        return original_get_text_metrics_a(dc, output);

    output->tmHeight = metrics.tmHeight;
    output->tmAscent = metrics.tmAscent;
    output->tmDescent = metrics.tmDescent;
    output->tmInternalLeading = metrics.tmInternalLeading;
    output->tmExternalLeading = metrics.tmExternalLeading;
    output->tmAveCharWidth = metrics.tmAveCharWidth;
    output->tmMaxCharWidth = metrics.tmMaxCharWidth;
    output->tmWeight = metrics.tmWeight;
    output->tmOverhang = metrics.tmOverhang;
    output->tmDigitizedAspectX = metrics.tmDigitizedAspectX;
    output->tmDigitizedAspectY = metrics.tmDigitizedAspectY;
    output->tmFirstChar = (BYTE)metrics.tmFirstChar;
    output->tmLastChar = (BYTE)metrics.tmLastChar;
    output->tmDefaultChar = (BYTE)metrics.tmDefaultChar;
    output->tmBreakChar = (BYTE)metrics.tmBreakChar;
    output->tmItalic = metrics.tmItalic;
    output->tmUnderlined = metrics.tmUnderlined;
    output->tmStruckOut = metrics.tmStruckOut;
    output->tmPitchAndFamily = metrics.tmPitchAndFamily;
    output->tmCharSet = metrics.tmCharSet;
    return TRUE;
}

static FARPROC hook_for_import(LPCSTR library, LPCSTR function)
{
    if (lstrcmpiA(library, "GDI32.dll") == 0)
    {
        if (lstrcmpA(function, "CreateFontA") == 0)
            return (FARPROC)hook_create_font_a;
        if (lstrcmpA(function, "CreateFontIndirectA") == 0)
            return (FARPROC)hook_create_font_indirect_a;
        if (lstrcmpA(function, "ExtTextOutA") == 0)
            return (FARPROC)hook_ext_text_out_a;
        if (lstrcmpA(function, "GetTextExtentPointA") == 0)
            return (FARPROC)hook_get_text_extent_point_a;
        if (lstrcmpA(function, "GetTextExtentPoint32A") == 0)
            return (FARPROC)hook_get_text_extent_point32_a;
        if (lstrcmpA(function, "GetTextMetricsA") == 0)
            return (FARPROC)hook_get_text_metrics_a;
    }
    else if (lstrcmpiA(library, "USER32.dll") == 0 && lstrcmpA(function, "DrawTextA") == 0)
    {
        return (FARPROC)hook_draw_text_a;
    }

    return NULL;
}

static BOOL install_text_hooks(HMODULE module)
{
    BYTE *base = (BYTE *)module;
    PIMAGE_DOS_HEADER dos_header = (PIMAGE_DOS_HEADER)base;
    PIMAGE_NT_HEADERS32 nt_headers;
    IMAGE_DATA_DIRECTORY imports;
    PIMAGE_IMPORT_DESCRIPTOR descriptor;
    BOOL patched = FALSE;

    if (!module || dos_header->e_magic != IMAGE_DOS_SIGNATURE)
        return FALSE;

    nt_headers = (PIMAGE_NT_HEADERS32)(base + dos_header->e_lfanew);
    if (nt_headers->Signature != IMAGE_NT_SIGNATURE || nt_headers->FileHeader.Machine != IMAGE_FILE_MACHINE_I386)
        return FALSE;

    imports = nt_headers->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!imports.VirtualAddress)
        return FALSE;

    descriptor = (PIMAGE_IMPORT_DESCRIPTOR)(base + imports.VirtualAddress);
    for (; descriptor->Name; ++descriptor)
    {
        LPCSTR library = (LPCSTR)(base + descriptor->Name);
        PIMAGE_THUNK_DATA32 names = (PIMAGE_THUNK_DATA32)(base + (descriptor->OriginalFirstThunk ? descriptor->OriginalFirstThunk : descriptor->FirstThunk));
        PIMAGE_THUNK_DATA32 addresses = (PIMAGE_THUNK_DATA32)(base + descriptor->FirstThunk);
        DWORD index;

        for (index = 0; names[index].u1.AddressOfData; ++index)
        {
            PIMAGE_IMPORT_BY_NAME import_name;
            FARPROC replacement;
            DWORD old_protection;
            DWORD restored_protection;

            if (IMAGE_SNAP_BY_ORDINAL32(names[index].u1.Ordinal))
                continue;

            import_name = (PIMAGE_IMPORT_BY_NAME)(base + names[index].u1.AddressOfData);
            replacement = hook_for_import(library, (LPCSTR)import_name->Name);
            if (!replacement)
                continue;

            if (!VirtualProtect(&addresses[index].u1.Function, sizeof(DWORD), PAGE_READWRITE, &old_protection))
                return FALSE;

            addresses[index].u1.Function = (DWORD)(uintptr_t)replacement;
            VirtualProtect(&addresses[index].u1.Function, sizeof(DWORD), old_protection, &restored_protection);
            patched = TRUE;
        }
    }

    FlushInstructionCache(GetCurrentProcess(), NULL, 0);
    return patched;
}

static BOOL initialize_hooks(void)
{
    HMODULE gdi = GetModuleHandleW(L"gdi32.dll");
    HMODULE user = GetModuleHandleW(L"user32.dll");

    if (!gdi || !user)
        return FALSE;

    original_draw_text_a = (DrawTextAProc)GetProcAddress(user, "DrawTextA");
    original_ext_text_out_a = (ExtTextOutAProc)GetProcAddress(gdi, "ExtTextOutA");
    original_get_text_extent_point_a = (GetTextExtentPointAProc)GetProcAddress(gdi, "GetTextExtentPointA");
    original_get_text_extent_point32_a = (GetTextExtentPoint32AProc)GetProcAddress(gdi, "GetTextExtentPoint32A");
    original_get_text_metrics_a = (GetTextMetricsAProc)GetProcAddress(gdi, "GetTextMetricsA");

    return original_draw_text_a && original_ext_text_out_a && original_get_text_extent_point_a
        && original_get_text_extent_point32_a && original_get_text_metrics_a;
}

static void fail_initialization(LPCWSTR message)
{
    MessageBoxW(NULL, message, L"Natalia Chinese patch", MB_OK | MB_ICONERROR);
    ExitProcess(ERROR_DLL_INIT_FAILED);
}

__declspec(dllexport) BOOL WINAPI NataliaTextHookInitialize(void)
{
    DWORD length;
    WCHAR *separator;

    if (hook_initialized)
        return TRUE;

    length = GetModuleFileNameW(NULL, font_path, MAX_PATH);
    if (!length || length >= MAX_PATH)
        fail_initialization(L"Could not resolve the patched executable path.");

    separator = wcsrchr(font_path, L'\\');
    if (!separator)
        fail_initialization(L"Could not resolve the game folder.");
    separator[1] = L'\0';
    if (lstrlenW(font_path) + lstrlenW(font_filename) >= MAX_PATH)
        fail_initialization(L"The game folder path is too long.");
    lstrcatW(font_path, font_filename);

    if (!AddFontResourceExW(font_path, FR_PRIVATE, NULL))
        fail_initialization(L"The required Natalia font is missing or invalid.");
    if (!initialize_hooks() || !install_text_hooks(GetModuleHandleW(NULL)))
    {
        RemoveFontResourceExW(font_path, FR_PRIVATE, NULL);
        fail_initialization(L"Could not install the Japanese-codepage text hooks.");
    }

    hook_initialized = TRUE;
    return TRUE;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved)
{
    (void)reserved;

    if (reason == DLL_PROCESS_ATTACH)
        DisableThreadLibraryCalls(instance);
    else if (reason == DLL_PROCESS_DETACH && hook_initialized)
        RemoveFontResourceExW(font_path, FR_PRIVATE, NULL);

    return TRUE;
}
