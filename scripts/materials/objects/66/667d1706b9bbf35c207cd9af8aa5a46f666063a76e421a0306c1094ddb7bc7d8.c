#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

typedef union {
    FARPROC generic;
    LPTHREAD_START_ROUTINE thread;
} ThreadFunction;

static void show_error(const wchar_t *message)
{
    MessageBoxW(NULL, message, L"蒼天の彼方 原生补丁", MB_OK | MB_ICONERROR);
}

static BOOL join_path(wchar_t *output, size_t capacity, const wchar_t *directory, const wchar_t *name)
{
    size_t length = wcslen(directory);
    if (length + 1 + wcslen(name) + 1 > capacity)
        return FALSE;
    wcscpy(output, directory);
    if (length && output[length - 1] != L'\\' && output[length - 1] != L'/')
        wcscat(output, L"\\");
    wcscat(output, name);
    return TRUE;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR command_line, int show_command)
{
    wchar_t launcher_path[MAX_PATH];
    wchar_t game_path[MAX_PATH];
    wchar_t hook_path[MAX_PATH];
    wchar_t game_directory[MAX_PATH];
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process = {0};
    HMODULE local_hook;
    FARPROC local_init;
    LPTHREAD_START_ROUTINE remote_load_library;
    LPTHREAD_START_ROUTINE remote_init;
    ThreadFunction load_library;
    SIZE_T path_bytes;
    LPVOID remote_path = NULL;
    HANDLE remote_thread = NULL;
    DWORD remote_module = 0;
    DWORD init_result = 0;
    BOOL created;
    wchar_t *separator;

    (void)instance;
    (void)previous;
    (void)command_line;
    (void)show_command;

    if (!GetModuleFileNameW(NULL, launcher_path, MAX_PATH)) {
        show_error(L"无法定位补丁启动器。");
        return 1;
    }
    separator = wcsrchr(launcher_path, L'\\');
    if (!separator) {
        show_error(L"无法定位游戏目录。");
        return 1;
    }
    *separator = L'\0';
    wcscpy(game_directory, launcher_path);

    if (!join_path(game_path, MAX_PATH, game_directory, L"souten.exe") ||
        !join_path(hook_path, MAX_PATH, game_directory, L"souten_zh_hook.dll")) {
        show_error(L"补丁路径过长。");
        return 1;
    }
    if (GetFileAttributesW(game_path) == INVALID_FILE_ATTRIBUTES ||
        GetFileAttributesW(hook_path) == INVALID_FILE_ATTRIBUTES) {
        show_error(L"请将补丁文件解压到蒼天の彼方游戏目录，再运行本启动器。");
        return 1;
    }

    local_hook = LoadLibraryW(hook_path);
    if (!local_hook) {
        show_error(L"无法载入字体补丁模块。");
        return 1;
    }
    local_init = GetProcAddress(local_hook, "NativePatchInit");
    if (!local_init)
        local_init = GetProcAddress(local_hook, "NativePatchInit@4");
    if (!local_init)
        local_init = GetProcAddress(local_hook, "_NativePatchInit@4");
    if (!local_init) {
        show_error(L"字体补丁模块缺少初始化入口。");
        FreeLibrary(local_hook);
        return 1;
    }

    startup.cb = sizeof(startup);
    created = CreateProcessW(game_path, NULL, NULL, NULL, FALSE, CREATE_SUSPENDED,
                             NULL, game_directory, &startup, &process);
    if (!created) {
        show_error(L"无法启动 souten.exe。");
        FreeLibrary(local_hook);
        return 1;
    }

    path_bytes = (wcslen(hook_path) + 1) * sizeof(wchar_t);
    remote_path = VirtualAllocEx(process.hProcess, NULL, path_bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remote_path || !WriteProcessMemory(process.hProcess, remote_path, hook_path, path_bytes, NULL)) {
        show_error(L"无法将字体补丁载入游戏进程。");
        TerminateProcess(process.hProcess, 1);
        goto cleanup;
    }

    load_library.generic = GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    remote_load_library = load_library.thread;
    remote_thread = CreateRemoteThread(process.hProcess, NULL, 0, remote_load_library, remote_path, 0, NULL);
    if (!remote_thread || WaitForSingleObject(remote_thread, INFINITE) != WAIT_OBJECT_0 ||
        !GetExitCodeThread(remote_thread, &remote_module) || !remote_module) {
        show_error(L"无法载入原生字体补丁模块。");
        TerminateProcess(process.hProcess, 1);
        goto cleanup;
    }
    CloseHandle(remote_thread);
    remote_thread = NULL;
    VirtualFreeEx(process.hProcess, remote_path, 0, MEM_RELEASE);
    remote_path = NULL;

    remote_init = (LPTHREAD_START_ROUTINE)(remote_module + ((BYTE *)local_init - (BYTE *)local_hook));
    remote_thread = CreateRemoteThread(process.hProcess, NULL, 0, remote_init, NULL, 0, NULL);
    if (!remote_thread || WaitForSingleObject(remote_thread, INFINITE) != WAIT_OBJECT_0 ||
        !GetExitCodeThread(remote_thread, &init_result) || !init_result) {
        show_error(L"游戏内字体初始化失败，游戏已停止启动。");
        TerminateProcess(process.hProcess, 1);
        goto cleanup;
    }
    CloseHandle(remote_thread);
    remote_thread = NULL;

    ResumeThread(process.hThread);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    FreeLibrary(local_hook);
    return 0;

cleanup:
    if (remote_thread)
        CloseHandle(remote_thread);
    if (remote_path)
        VirtualFreeEx(process.hProcess, remote_path, 0, MEM_RELEASE);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    FreeLibrary(local_hook);
    return 1;
}
