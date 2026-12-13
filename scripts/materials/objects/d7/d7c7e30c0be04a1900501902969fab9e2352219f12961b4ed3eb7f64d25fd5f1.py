"""Accepted PSP tool template UI with explicitly validated growth extension."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import argparse
import json
import queue
import sys
import threading
from patch_engine import CONFIG, TITLE, DISC_ID, read_payload, inspect_source, transform
FORMAT = 'PSP_ISO_FILE_COPY_ZLIB_V2'

def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument('--apply', nargs=2, metavar=('SOURCE', 'OUTPUT'))
    parser.add_argument('--verify', metavar='SOURCE')
    parser.add_argument('--self-check', action='store_true')
    parser.add_argument('--gui-self-test', type=Path)
    parser.add_argument('--result-json', type=Path)
    args = parser.parse_args()
    if not (args.apply or args.verify or args.self_check):
        gui(args.gui_self_test)
        return 0
    result, code = (None, 0)
    try:
        if args.self_check:
            manifest, segments = read_payload()
            result = {'status': 'PASS_EMBEDDED_PAYLOAD', 'files': len(manifest['files']), 'segments': len(segments), 'format': FORMAT}
        elif args.verify:
            result = inspect_source(args.verify)
        else:
            result = transform(*args.apply)
            result['status'] = 'PASS'
    except Exception as exc:
        result, code = ({'status': 'FAIL', 'error': str(exc)}, 1)
    if args.result_json:
        with args.result_json.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
    if sys.stdout:
        print(json.dumps(result, ensure_ascii=False))
    return code

def default_output(source):
    source = Path(source)
    return source.with_name(source.stem + '_简体中文.iso')

def gui(probe_report=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    root = tk.Tk()
    root.title(TITLE)
    root.geometry('770x410')
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=20)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text=TITLE, font=('Microsoft YaHei UI', 14, 'bold')).pack(anchor='w')
    ttk.Label(frame, text=f'选择日版原盘 {DISC_ID}，生成一个新的汉化 ISO。原版文件会保留。', padding=(0, 10, 0, 14)).pack(anchor='w')
    source, target = (tk.StringVar(), tk.StringVar())
    buttons = []

    def choose_source():
        value = filedialog.askopenfilename(title='选择未修改的日版 ISO', filetypes=[('PSP ISO', '*.iso')])
        if value:
            source.set(value)
            target.set(str(default_output(value)))
    source.trace_add('write', lambda *args: target.set(str(default_output(source.get()))) if source.get() else target.set(''))
    for label, variable, command in (('原版 ISO', source, choose_source), ('输出 ISO', target, None)):
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=5)
        ttk.Label(row, text=label, width=10).pack(side='left')
        ttk.Entry(row, textvariable=variable, state='normal' if command else 'readonly').pack(side='left', fill='x', expand=True, padx=(0, 8))
        if command:
            button = ttk.Button(row, text='浏览…', command=command)
            button.pack(side='right')
            buttons.append(button)
    status = tk.StringVar(value='')
    ttk.Label(frame, textvariable=status, padding=(0, 12, 0, 8)).pack(anchor='w')
    progressbar = ttk.Progressbar(frame, maximum=100)
    progressbar.pack(fill='x')
    events = queue.Queue()
    running = [False]

    def poll():
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == 'progress':
                    fraction, text = value
                    progressbar['value'] = fraction * 100
                    status.set(text)
                else:
                    running[0] = False
                    for button in buttons:
                        button['state'] = 'normal'
                    if kind == 'done':
                        messagebox.showinfo('已完成', '新的汉化 ISO 已生成并校验：\n' + value['output'])
                    else:
                        status.set('未完成：请按提示检查文件。')
                        messagebox.showerror('未完成', str(value))
        except queue.Empty:
            pass
        root.after(100, poll)

    def start():
        if not source.get() or not target.get():
            messagebox.showinfo('请选择文件', '请先选择原版 ISO 和新文件的保存位置。')
            return
        running[0] = True
        for button in buttons:
            button['state'] = 'disabled'
        selected_source, selected_target = (source.get(), target.get())

        def safe_worker():
            try:
                result = transform(selected_source, selected_target, lambda n, t: events.put(('progress', (n / 100, t))))
                events.put(('done', result))
            except Exception as exc:
                events.put(('error', str(exc)))
        threading.Thread(target=safe_worker, daemon=True).start()
    button = ttk.Button(frame, text='生成汉化 ISO', command=start)
    button.pack(anchor='e', pady=15)
    buttons.append(button)
    root.protocol('WM_DELETE_WINDOW', lambda: messagebox.showinfo('正在生成', '请等待当前生成和校验完成。') if running[0] else root.destroy())
    poll()
    if probe_report:

        def probe():
            root.update_idletasks()
            all_widgets = []

            def walk(parent):
                for widget in parent.winfo_children():
                    all_widgets.append(widget)
                    walk(widget)
            walk(root)
            fits = all((w.winfo_ismapped() and w.winfo_rootx() >= root.winfo_rootx() and (w.winfo_rooty() >= root.winfo_rooty()) and (w.winfo_rootx() + w.winfo_width() <= root.winfo_rootx() + root.winfo_width()) and (w.winfo_rooty() + w.winfo_height() <= root.winfo_rooty() + root.winfo_height()) for w in all_widgets))
            result = {'title': root.title(), 'mapped': bool(root.winfo_ismapped()), 'buttons': [str(b.cget('text')) for b in buttons], 'all_widgets_fit': fits, 'client_size': [root.winfo_width(), root.winfo_height()], 'payload_checked': bool(read_payload()), 'game_launched': False}
            with Path(probe_report).open('x', encoding='utf-8') as stream:
                json.dump(result, stream, ensure_ascii=False, indent=2)
            root.destroy()
        root.after(1200, probe)
    root.mainloop()
if __name__ == '__main__':
    sys.exit(main())
