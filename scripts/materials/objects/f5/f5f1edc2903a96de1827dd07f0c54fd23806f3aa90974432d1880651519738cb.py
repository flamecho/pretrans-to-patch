"""Simple Chinese Tk GUI for the exact Miyako PSP delta bundle."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import queue
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from miyako_delta import PatchCancelled, PatchError, apply_delta, file_sha, validate_manifest
APP_TITLE = '雅恋 ～MIYAKO～ あわゆきのうたげ · 汉化补丁工具'
SOURCE_IDENTITY = {'size': 1511391232, 'sha256': '7395503ee99a2fdee13f62df6a85b020fd26d1456d28fcfeccbdb41cbccb9242'}
PHASES = _ptp_config.value('phases_b9bbdf25b3')

def runtime_bundle():
    root = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
    return root / 'bundle'

def load_bundle(folder):
    folder = Path(folder)
    manifest_path = folder / 'release_manifest.json'
    if not manifest_path.is_file():
        raise PatchError('PAYLOAD_NOT_READY', '工具尚未装入正式补丁数据。')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    validate_manifest(manifest)
    if manifest.get('release_ready') is not True:
        raise PatchError('PAYLOAD_NOT_READY', '当前数据仍是构建候选，尚未冻结为正式补丁。')
    if manifest['source'] != SOURCE_IDENTITY:
        raise PatchError('SOURCE_IDENTITY_MISMATCH', '补丁支持的原版与本工具不一致。')
    patch = folder / manifest['delta']['filename']
    if not patch.is_file():
        raise PatchError('PATCH_MISSING', '缺少补丁数据。')
    licenses = manifest.get('licenses')
    if not isinstance(licenses, list) or not licenses:
        raise PatchError('LICENSES_MISSING', '补丁缺少字体授权说明。')
    for entry in licenses:
        filename = entry.get('filename')
        if not isinstance(filename, str) or Path(filename).name != filename or '/' in filename or ('\\' in filename):
            raise PatchError('LICENSES_INVALID', '字体授权说明的路径无效。')
        path = folder / 'licenses' / filename
        if not path.is_file() or path.stat().st_size != entry.get('size') or file_sha(path) != entry.get('sha256'):
            raise PatchError('LICENSES_INVALID', '字体授权说明校验失败。')
    return (manifest, patch)

class App:

    def __init__(self, root, *, bundle_dir=None):
        self.root = root
        self.bundle_dir = Path(bundle_dir) if bundle_dir is not None else runtime_bundle()
        self.events = queue.Queue()
        self.cancel_event = threading.Event()
        self.working = False
        self.close_after_work = False
        self.manifest = None
        self.patch = None
        self.source = tk.StringVar()
        self.output = tk.StringVar()
        self.status = tk.StringVar(value='请选择原版 ISO 和新的输出位置。')
        self.percent = tk.DoubleVar(value=0)
        root.title(APP_TITLE)
        root.geometry('700x340')
        root.minsize(620, 340)
        root.protocol('WM_DELETE_WINDOW', self.close)
        outer = ttk.Frame(root, padding=20)
        outer.pack(fill='both', expand=True)
        ttk.Label(outer, text='生成汉化版 ISO', font=('Microsoft YaHei UI', 15, 'bold')).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 8))
        ttk.Label(outer, text='请选择支持的日文原版。原版文件只读；输出文件需要使用新名称。', wraplength=640).grid(row=1, column=0, columnspan=3, sticky='w', pady=(0, 18))
        ttk.Label(outer, text='日文原版 ISO').grid(row=2, column=0, sticky='w', padx=(0, 10), pady=7)
        self.source_entry = ttk.Entry(outer, textvariable=self.source)
        self.source_entry.grid(row=2, column=1, sticky='ew', pady=7)
        self.source_button = ttk.Button(outer, text='选择文件…', command=self.choose_source)
        self.source_button.grid(row=2, column=2, padx=(10, 0), pady=7)
        ttk.Label(outer, text='汉化 ISO 输出').grid(row=3, column=0, sticky='w', padx=(0, 10), pady=7)
        self.output_entry = ttk.Entry(outer, textvariable=self.output)
        self.output_entry.grid(row=3, column=1, sticky='ew', pady=7)
        self.output_button = ttk.Button(outer, text='选择位置…', command=self.choose_output)
        self.output_button.grid(row=3, column=2, padx=(10, 0), pady=7)
        self.progress = ttk.Progressbar(outer, maximum=100, variable=self.percent)
        self.progress.grid(row=4, column=0, columnspan=3, sticky='ew', pady=(20, 8))
        ttk.Label(outer, textvariable=self.status, wraplength=640).grid(row=5, column=0, columnspan=3, sticky='w')
        controls = ttk.Frame(outer)
        controls.grid(row=6, column=0, columnspan=3, sticky='e', pady=(20, 0))
        self.cancel_button = ttk.Button(controls, text='取消处理', command=self.cancel, state='disabled')
        self.cancel_button.pack(side='left', padx=(0, 10))
        self.start_button = ttk.Button(controls, text='开始生成', command=self.start)
        self.start_button.pack(side='left')
        outer.columnconfigure(1, weight=1)
        try:
            self.manifest, self.patch = load_bundle(self.bundle_dir)
        except Exception as error:
            self.status.set(str(error))
            self.start_button.configure(state='disabled')
        root.after(80, self.poll)

    def choose_source(self):
        path = filedialog.askopenfilename(title='选择日文原版 ISO', filetypes=[('PSP ISO', '*.iso'), ('所有文件', '*.*')])
        if path:
            self.source.set(path)
            if not self.output.get():
                source = Path(path)
                self.output.set(str(source.with_name(source.stem + ' 简体中文.iso')))

    def choose_output(self):
        path = filedialog.asksaveasfilename(title='选择汉化版 ISO 的输出位置', defaultextension='.iso', confirmoverwrite=False, initialfile=Path(self.output.get()).name if self.output.get() else '雅恋 ～MIYAKO～ あわゆきのうたげ_简体中文.iso', filetypes=[('PSP ISO', '*.iso')])
        if path:
            self.output.set(path)

    def set_busy(self, busy):
        for control in (self.source_entry, self.output_entry, self.source_button, self.output_button, self.start_button):
            control.configure(state='disabled' if busy else 'normal')
        self.cancel_button.configure(state='normal' if busy else 'disabled')

    def start(self):
        if self.working or self.manifest is None or self.patch is None:
            return
        if not self.source.get().strip() or not self.output.get().strip():
            messagebox.showerror('请选择文件', '请选择原版 ISO 和输出位置。', parent=self.root)
            return
        self.cancel_event.clear()
        self.working = True
        self.set_busy(True)
        self.percent.set(0)
        self.status.set('正在准备……')
        source, output = (self.source.get().strip(), self.output.get().strip())

        def worker():
            last_phase, last_percent = (None, -1)

            def progress(phase, done, total):
                nonlocal last_phase, last_percent
                lower, upper, description = PHASES[phase]
                percent = lower + (upper - lower) * (done / total if total else 0)
                if phase != last_phase or percent >= last_percent + 0.2 or done == total:
                    self.events.put(('progress', (percent, description)))
                    last_phase, last_percent = (phase, percent)
            try:
                result = apply_delta(source, output, self.patch, self.manifest, cancelled=self.cancel_event.is_set, progress=progress)
                self.events.put(('success', result))
            except PatchCancelled as error:
                self.events.put(('cancelled', str(error)))
            except Exception as error:
                self.events.put(('error', str(error)))
        threading.Thread(target=worker, name='miyako-iso-builder', daemon=False).start()

    def cancel(self):
        if self.working:
            self.cancel_event.set()
            self.cancel_button.configure(state='disabled')
            self.status.set('正在取消并清理未完成文件，请稍候……')

    def close(self):
        if self.working:
            self.close_after_work = True
            self.cancel()
        else:
            self.root.destroy()

    def poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == 'progress':
                    self.percent.set(data[0])
                    if not self.cancel_event.is_set():
                        self.status.set(data[1])
                    continue
                self.working = False
                self.set_busy(False)
                if kind == 'success':
                    self.percent.set(100)
                    self.status.set('已完成，汉化版 ISO 已通过完整校验。')
                    if not self.close_after_work:
                        messagebox.showinfo('生成完成', f"汉化版 ISO 已保存到：\n{data['output']}", parent=self.root)
                elif kind == 'cancelled':
                    self.percent.set(0)
                    self.status.set(data)
                else:
                    self.percent.set(0)
                    self.status.set('处理未完成。')
                    if not self.close_after_work:
                        messagebox.showerror('未能生成', data, parent=self.root)
                if self.close_after_work:
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

def main():
    root = tk.Tk()
    App(root)
    root.mainloop()
if __name__ == '__main__':
    main()
