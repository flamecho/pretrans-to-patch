#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include "patch_core.h"

#define ID_SOURCE 1001
#define ID_TARGET 1002
#define ID_BROWSE_SOURCE 1003
#define ID_BROWSE_TARGET 1004
#define ID_START 1005
#define ID_CANCEL 1006
#define ID_OPEN 1007
#define ID_SAVE_LOG 1008
#define ID_STATUS 1009
#define ID_LOG 1010
#define ID_PROGRESS 1011
#define ID_DETAILS 1012
#define WM_UPDATE (WM_APP + 1)
#define WM_FINISHED (WM_APP + 2)

static HWND window, source_edit, target_edit, source_button, target_button;
static HWND title_label, hint_label, source_label, target_label, foot_label;
static HWND start_button, cancel_button, open_button, save_button, status_label, progress, log_edit;
static HWND details_button;
static HFONT font, heading_font;
static HANDLE worker, cancel_event;
static int busy, close_after, successful, dpi = 96;
static int details_visible, custom_output, setting_suggestion;
static wchar_t completed_target[JN_PATH];

typedef struct { int percent; wchar_t status[256]; wchar_t *log; } update;
typedef struct { wchar_t source[JN_PATH], target[JN_PATH]; } paths;

static void layout(void);
static void show_details(int visible);

static int px(int value) { return MulDiv(value, dpi, 96); }
static void place(HWND child, int x, int y, int width, int height) {
    MoveWindow(child, px(x), px(y), px(width), px(height), TRUE);
}
static void append_log(const wchar_t *text) {
    if (!text) return;
    int length = GetWindowTextLengthW(log_edit);
    SendMessageW(log_edit, EM_SETSEL, length, length);
    SendMessageW(log_edit, EM_REPLACESEL, FALSE, (LPARAM)text);
    SendMessageW(log_edit, EM_REPLACESEL, FALSE, (LPARAM)L"\r\n");
    SendMessageW(log_edit, EM_SCROLLCARET, 0, 0);
}
static void notify_ui(void *context, int percent, const wchar_t *status, const wchar_t *log) {
    (void)context;
    update *u = calloc(1, sizeof(*u));
    if (!u) return;
    u->percent = percent;
    wcsncpy(u->status, status, 255);
    if (log) u->log = _wcsdup(log);
    if (!PostMessageW(window, WM_UPDATE, 0, (LPARAM)u)) { free(u->log); free(u); }
}
static DWORD WINAPI run_worker(void *data) {
    paths *p = data;
    HRSRC resource = FindResourceW(NULL, MAKEINTRESOURCEW(101), RT_RCDATA);
    HGLOBAL loaded = resource ? LoadResource(NULL, resource) : NULL;
    patch_job job = {p->source, p->target, loaded ? LockResource(loaded) : NULL,
                     resource ? SizeofResource(NULL, resource) : 0, cancel_event, notify_ui, NULL};
    int result = patch_run(&job);
    if (!result) wcscpy(completed_target, p->target);
    free(p);
    PostMessageW(window, WM_FINISHED, (WPARAM)result, 0);
    return (DWORD)result;
}
static void set_busy(int value) {
    busy = value;
    EnableWindow(source_edit, !value); EnableWindow(target_edit, !value);
    EnableWindow(source_button, !value); EnableWindow(target_button, !value);
    EnableWindow(start_button, !value); EnableWindow(cancel_button, value);
    EnableWindow(save_button, !value); EnableWindow(open_button, !value && successful);
    ShowWindow(cancel_button, value ? SW_SHOW : SW_HIDE);
    ShowWindow(open_button, successful || details_visible ? SW_SHOW : SW_HIDE);
}
static void suggest_output(void) {
    if (!source_edit || !target_edit || custom_output) return;
    wchar_t *path = calloc(JN_PATH, sizeof(wchar_t));
    if (!path) return;
    GetWindowTextW(source_edit, path, JN_PATH);
    if (*path && wcslen(path) < JN_PATH - 64) {
        wchar_t *dot = wcsrchr(path, L'.'), *slash = wcsrchr(path, L'\\');
        if (dot && (!slash || dot > slash)) *dot = 0;
        wcscat(path, L"_简体中文.iso");
    }
    setting_suggestion = 1;
    SetWindowTextW(target_edit, path);
    setting_suggestion = 0;
    free(path);
}
static void begin_patch(void) {
    if (busy) return;
    paths *p = calloc(1, sizeof(*p));
    if (!p) { SetWindowTextW(status_label, L"内存不足，无法开始。"); return; }
    GetWindowTextW(source_edit, p->source, JN_PATH);
    GetWindowTextW(target_edit, p->target, JN_PATH);
    SetWindowTextW(log_edit, L"");
    SendMessageW(progress, PBM_SETPOS, 0, 0);
    successful = 0;
    cancel_event = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (!cancel_event) { free(p); append_log(L"错误：无法创建处理任务。"); return; }
    set_busy(1);
    SetWindowTextW(status_label, L"0%  正在准备");
    worker = CreateThread(NULL, 0, run_worker, p, 0, NULL);
    if (!worker) {
        free(p); CloseHandle(cancel_event); cancel_event = NULL; set_busy(0);
        append_log(L"错误：无法启动后台处理，请关闭其他程序后重试。");
        SetWindowTextW(status_label, L"处理未启动");
    }
}
static void choose_source(void) {
    wchar_t *path = calloc(JN_PATH, sizeof(wchar_t));
    if (!path) return;
    GetWindowTextW(source_edit, path, JN_PATH);
    OPENFILENAMEW dialog = {0};
    dialog.lStructSize = sizeof(dialog); dialog.hwndOwner = window;
    dialog.lpstrFile = path; dialog.nMaxFile = JN_PATH;
    dialog.lpstrFilter = L"PSP ISO 镜像 (*.iso)\0*.iso\0所有文件\0*.*\0";
    dialog.lpstrTitle = L"选择原版 Jewelic Nightmare 日版 ISO（ULJM06326）";
    dialog.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR;
    if (GetOpenFileNameW(&dialog)) {
        SetWindowTextW(source_edit, path);
        suggest_output();
    } else if (CommDlgExtendedError()) append_log(L"错误：无法打开文件选择窗口。可在输入框中填写完整路径。");
    free(path);
}
static void choose_target(void) {
    wchar_t *path = calloc(JN_PATH, sizeof(wchar_t));
    if (!path) return;
    GetWindowTextW(target_edit, path, JN_PATH);
    if (!*path) wcscpy(path, L"Jewelic_Nightmare_简体中文.iso");
    OPENFILENAMEW dialog = {0};
    dialog.lStructSize = sizeof(dialog); dialog.hwndOwner = window;
    dialog.lpstrFile = path; dialog.nMaxFile = JN_PATH;
    dialog.lpstrFilter = L"ISO 镜像 (*.iso)\0*.iso\0";
    dialog.lpstrDefExt = L"iso";
    dialog.lpstrTitle = L"选择汉化 ISO 的新文件名（不会覆盖已有文件）";
    dialog.Flags = OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR;
    if (GetSaveFileNameW(&dialog)) { custom_output = 1; SetWindowTextW(target_edit, path); }
    else if (CommDlgExtendedError()) append_log(L"错误：无法打开保存位置窗口。可在输入框中填写完整路径。");
    free(path);
}
static void save_log(void) {
    wchar_t path[JN_PATH] = L"Jewelic_Nightmare_处理日志.txt";
    OPENFILENAMEW dialog = {0};
    dialog.lStructSize = sizeof(dialog); dialog.hwndOwner = window;
    dialog.lpstrFile = path; dialog.nMaxFile = JN_PATH;
    dialog.lpstrFilter = L"文本日志 (*.txt)\0*.txt\0";
    dialog.lpstrDefExt = L"txt"; dialog.lpstrTitle = L"保存处理日志（选择新的文件名）";
    dialog.Flags = OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR;
    if (!GetSaveFileNameW(&dialog)) return;
    int length = GetWindowTextLengthW(log_edit);
    wchar_t *text = calloc((size_t)length + 1, sizeof(wchar_t));
    if (!text) return;
    GetWindowTextW(log_edit, text, length + 1);
    int bytes = WideCharToMultiByte(CP_UTF8, 0, text, length, NULL, 0, NULL, NULL);
    char *utf8 = malloc((size_t)bytes + 3);
    if (!utf8) { free(text); return; }
    memcpy(utf8, "\xef\xbb\xbf", 3);
    WideCharToMultiByte(CP_UTF8, 0, text, length, utf8 + 3, bytes, NULL, NULL);
    HANDLE file = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD written = 0;
    if (file == INVALID_HANDLE_VALUE || !WriteFile(file, utf8, (DWORD)bytes + 3, &written, NULL) || written != (DWORD)bytes + 3)
        MessageBoxW(window, L"日志保存失败：请检查文件夹权限，或为日志选择未使用的文件名。", L"保存日志", MB_OK | MB_ICONERROR);
    else append_log(L"处理日志已保存。");
    if (file != INVALID_HANDLE_VALUE) CloseHandle(file);
    free(text); free(utf8);
}
static HWND control(const wchar_t *kind, const wchar_t *text, DWORD style, int id) {
    HWND child = CreateWindowExW(!wcscmp(kind, L"EDIT") ? WS_EX_CLIENTEDGE : 0,
        kind, text, WS_CHILD | WS_VISIBLE | style, 0, 0, 0, 0, window,
        (HMENU)(INT_PTR)id, GetModuleHandleW(NULL), NULL);
    SendMessageW(child, WM_SETFONT, (WPARAM)font, TRUE);
    return child;
}
static void layout(void) {
    RECT r; GetClientRect(window, &r);
    int width = MulDiv(r.right, 96, dpi), height = MulDiv(r.bottom, 96, dpi);
    place(title_label, 20, 18, width - 40, 30);
    place(hint_label, 20, 56, width - 40, 40);
    place(source_label, 20, 111, 88, 26);
    place(source_edit, 108, 107, width - 228, 32);
    place(source_button, width - 100, 107, 80, 32);
    place(target_label, 20, 157, 88, 26);
    place(target_edit, 108, 153, width - 228, 32);
    place(target_button, width - 100, 153, 80, 32);
    place(status_label, 20, 207, width - 40, 26);
    place(progress, 20, 241, width - 40, 20);
    place(start_button, width - 170, 280, 150, 36);
    place(cancel_button, width - 270, 280, 88, 36);
    place(details_button, 20, 282, 104, 32);
    place(open_button, details_visible ? width - 300 : 138, details_visible ? height - 78 : 282, 160, 32);
    place(save_button, width - 124, height - 78, 104, 32);
    place(log_edit, 20, 334, width - 40, height > 450 ? height - 430 : 20);
    place(foot_label, 20, height - 40, width - 40, 26);
}
static void show_details(int visible) {
    if (details_visible == visible) return;
    details_visible = visible;
    ShowWindow(log_edit, visible ? SW_SHOW : SW_HIDE);
    ShowWindow(save_button, visible ? SW_SHOW : SW_HIDE);
    ShowWindow(open_button, visible || successful ? SW_SHOW : SW_HIDE);
    SetWindowTextW(details_button, visible ? L"收起日志" : L"处理日志");
    if (!IsZoomed(window)) {
        RECT old, wanted;
        GetWindowRect(window, &old);
        GetClientRect(window, &wanted);
        wanted.bottom = px(visible ? 640 : 410);
        AdjustWindowRectEx(&wanted, WS_OVERLAPPEDWINDOW, FALSE, WS_EX_CONTROLPARENT);
        MONITORINFO monitor = {0}; monitor.cbSize = sizeof(monitor);
        GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &monitor);
        int height = wanted.bottom - wanted.top, y = old.top;
        int available = monitor.rcWork.bottom - monitor.rcWork.top;
        if (height > available) height = available;
        if (y + height > monitor.rcWork.bottom) y = monitor.rcWork.bottom - height;
        SetWindowPos(window, NULL, old.left, y, old.right-old.left, height, SWP_NOZORDER);
    }
    layout();
}
static LRESULT CALLBACK window_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_CREATE: {
        window = hwnd;
        HDC dc = GetDC(hwnd); dpi = GetDeviceCaps(dc, LOGPIXELSY); ReleaseDC(hwnd, dc);
        font = CreateFontW(-px(16), 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
                           OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Microsoft YaHei UI");
        heading_font = CreateFontW(-px(20), 0, 0, 0, FW_SEMIBOLD, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
                           OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Microsoft YaHei UI");
        title_label = control(L"STATIC", L"Jewelic Nightmare 简体中文补丁", 0, 0);
        SendMessageW(title_label, WM_SETFONT, (WPARAM)heading_font, TRUE);
        hint_label = control(L"STATIC", L"选择日版原盘 ULJM06326，生成一个新的汉化 ISO。原版文件会保留。\r\n按内部文件内容核验，兼容相同内容的不同镜像布局。", 0, 0);
        source_label = control(L"STATIC", L"原版 ISO", 0, 0);
        target_label = control(L"STATIC", L"输出 ISO", 0, 0);
        source_edit = control(L"EDIT", L"", WS_TABSTOP | ES_AUTOHSCROLL, ID_SOURCE);
        target_edit = control(L"EDIT", L"", WS_TABSTOP | ES_AUTOHSCROLL, ID_TARGET);
        SendMessageW(source_edit, EM_SETLIMITTEXT, JN_PATH - 64, 0);
        SendMessageW(target_edit, EM_SETLIMITTEXT, JN_PATH - 64, 0);
        source_button = control(L"BUTTON", L"浏览…", WS_TABSTOP, ID_BROWSE_SOURCE);
        target_button = control(L"BUTTON", L"更改…", WS_TABSTOP, ID_BROWSE_TARGET);
        start_button = control(L"BUTTON", L"生成汉化 ISO", WS_TABSTOP | BS_DEFPUSHBUTTON, ID_START);
        cancel_button = control(L"BUTTON", L"取消", WS_TABSTOP, ID_CANCEL);
        open_button = control(L"BUTTON", L"打开输出文件夹", WS_TABSTOP, ID_OPEN);
        save_button = control(L"BUTTON", L"保存日志", WS_TABSTOP, ID_SAVE_LOG);
        details_button = control(L"BUTTON", L"处理日志", WS_TABSTOP, ID_DETAILS);
        progress = control(PROGRESS_CLASSW, L"", PBS_SMOOTH, ID_PROGRESS);
        SendMessageW(progress, PBM_SETRANGE32, 0, 100);
        status_label = control(L"STATIC", L"等待选择文件", SS_LEFTNOWORDWRAP, ID_STATUS);
        log_edit = control(L"EDIT", L"", ES_MULTILINE | ES_READONLY | ES_AUTOVSCROLL | WS_VSCROLL | WS_TABSTOP, ID_LOG);
        SendMessageW(log_edit, EM_SETLIMITTEXT, 2000000, 0);
        foot_label = control(L"STATIC", L"默认在原盘旁生成“原文件名_简体中文.iso”；可更改位置，不覆盖已有文件。", 0, 0);
        ShowWindow(log_edit, SW_HIDE); ShowWindow(save_button, SW_HIDE);
        set_busy(0);
        append_log(L"请选择原版 ISO。输出默认在原盘旁，也可点击“更改…”另选位置。处理详情会保存在此日志区。");
        layout();
        return 0;
    }
    case WM_SIZE: layout(); return 0;
    case WM_GETMINMAXINFO: {
        MINMAXINFO *m = (MINMAXINFO *)lp;
        m->ptMinTrackSize.x = px(720); m->ptMinTrackSize.y = px(details_visible ? 600 : 440);
        return 0;
    }
    case WM_COMMAND:
        if (HIWORD(wp) == EN_CHANGE) {
            if (LOWORD(wp) == ID_SOURCE) suggest_output();
            if (LOWORD(wp) == ID_TARGET && !setting_suggestion)
                custom_output = GetWindowTextLengthW(target_edit) != 0;
        }
        switch (LOWORD(wp)) {
        case ID_BROWSE_SOURCE: if (!busy) choose_source(); break;
        case ID_BROWSE_TARGET: if (!busy) choose_target(); break;
        case ID_START: begin_patch(); break;
        case ID_DETAILS: show_details(!details_visible); break;
        case ID_CANCEL:
            if (busy) { SetEvent(cancel_event); EnableWindow(cancel_button, FALSE); SetWindowTextW(status_label, L"正在取消，请等待当前读写结束…"); }
            break;
        case ID_OPEN:
            if (successful && !busy) {
                wchar_t *args = calloc(JN_PATH + 32, sizeof(wchar_t));
                if (args) {
                    _snwprintf(args, JN_PATH + 31, L"/select,\"%ls\"", completed_target);
                    if ((INT_PTR)ShellExecuteW(hwnd, L"open", L"explorer.exe", args, NULL, SW_SHOWNORMAL) <= 32)
                        append_log(L"无法打开资源管理器，请从上方日志复制输出路径。");
                    free(args);
                }
            }
            break;
        case ID_SAVE_LOG: if (!busy) save_log(); break;
        }
        return 0;
    case WM_UPDATE: {
        update *u = (update *)lp;
        wchar_t label[300] = {0}; _snwprintf(label, 299, L"%d%%  %ls", u->percent, u->status);
        SetWindowTextW(status_label, label);
        SendMessageW(progress, PBM_SETPOS, u->percent, 0);
        append_log(u->log); free(u->log); free(u);
        return 0;
    }
    case WM_FINISHED:
        if (worker) CloseHandle(worker);
        if (cancel_event) CloseHandle(cancel_event);
        worker = NULL; cancel_event = NULL;
        successful = wp == 0; set_busy(0);
        if (wp == 1) show_details(1);
        if (close_after) DestroyWindow(hwnd);
        return 0;
    case WM_CLOSE:
        if (busy) {
            if (MessageBoxW(hwnd, L"正在处理 ISO。是否取消处理并在安全停止后关闭？\r\n未完成的临时文件会保留，原版 ISO 不变。", L"取消并关闭", MB_YESNO | MB_ICONQUESTION) == IDYES) {
                close_after = 1; SetEvent(cancel_event); EnableWindow(cancel_button, FALSE);
            }
        } else DestroyWindow(hwnd);
        return 0;
    case WM_DESTROY: DeleteObject(font); DeleteObject(heading_font); PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, wchar_t *command, int show) {
    (void)previous; (void)command;
    INITCOMMONCONTROLSEX controls = {sizeof(controls), ICC_PROGRESS_CLASS};
    InitCommonControlsEx(&controls);
    WNDCLASSEXW cls = {0};
    cls.cbSize = sizeof(cls); cls.lpfnWndProc = window_proc; cls.hInstance = instance;
    cls.lpszClassName = L"JewelicIsoGui130"; cls.hCursor = LoadCursorW(NULL, IDC_ARROW);
    cls.hIcon = LoadIconW(NULL, IDI_APPLICATION); cls.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1);
    if (!RegisterClassExW(&cls)) return 1;
    HWND main_window = CreateWindowExW(WS_EX_CONTROLPARENT, cls.lpszClassName,
        L"Jewelic Nightmare 简体中文补丁", WS_OVERLAPPEDWINDOW,
        CW_USEDEFAULT, CW_USEDEFAULT, 920, 730, NULL, NULL, instance, NULL);
    if (!main_window) return 1;
    RECT wanted = {0, 0, px(770), px(410)};
    AdjustWindowRectEx(&wanted, WS_OVERLAPPEDWINDOW, FALSE, WS_EX_CONTROLPARENT);
    MONITORINFO monitor = {0}; monitor.cbSize = sizeof(monitor);
    GetMonitorInfoW(MonitorFromWindow(main_window, MONITOR_DEFAULTTONEAREST), &monitor);
    int width = wanted.right - wanted.left, height = wanted.bottom - wanted.top;
    int available_width = monitor.rcWork.right - monitor.rcWork.left;
    int available_height = monitor.rcWork.bottom - monitor.rcWork.top;
    if (width > available_width) width = available_width;
    if (height > available_height) height = available_height;
    SetWindowPos(main_window, NULL, monitor.rcWork.left + (available_width - width) / 2,
                 monitor.rcWork.top + (available_height - height) / 2, width, height, SWP_NOZORDER);
    ShowWindow(main_window, show);
    /* Some launchers inherit a maximized startup flag. Start in the intended
       compact normal rectangle, while retaining normal user resizing later. */
    if (IsZoomed(main_window)) ShowWindow(main_window, SW_RESTORE);
    UpdateWindow(main_window);
    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (!IsDialogMessageW(main_window, &msg)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    }
    return (int)msg.wParam;
}
