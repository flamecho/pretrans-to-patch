from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import io
import os
import queue
import shutil
import sys
import threading
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import pycdlib
APP_TITLE = 'クロノスタシア PSP 中文补丁工具 · 2026.12.03'
PATCH_FILES = {'/PSP_GAME/SYSDIR/EBOOT.BIN': 'PSP_GAME/SYSDIR/EBOOT.BIN', '/PSP_GAME/USRDIR/MES.DAT': 'PSP_GAME/USRDIR/MES.DAT', '/PSP_GAME/USRDIR/RES.DAT': 'PSP_GAME/USRDIR/RES.DAT'}
ORIGINAL_SHA256 = {'/PSP_GAME/SYSDIR/EBOOT.BIN': 'b7e0dce0f1bf4cc7c0c13c6dfd15f0aed86a184fdf81849a4c3be97399768b79', '/PSP_GAME/USRDIR/MES.DAT': '4a7145de4a99665c51733cff42a7cdb94b35c74b199bb55847d4a2a9f16cbfe3', '/PSP_GAME/USRDIR/RES.DAT': 'cb20d40b7e6af0c0391286486a75d8bcfbcdf6364d0b0c3b03565ba641843fbd'}
PATCH_SHA256 = {'/PSP_GAME/SYSDIR/EBOOT.BIN': '1f0a5a1e33af86b0af9d9f89ac4153727749a908d408df66e2527c3368d738d6', '/PSP_GAME/USRDIR/MES.DAT': '69ec19a6555772aab772afe1e17ca0d9a21e64e9e858a53e6fe9f1c9694fefe3', '/PSP_GAME/USRDIR/RES.DAT': '974a55691faf8a5a232214c73a5e519948389be94a69c4d9a85d2e8bbbc3c5e7'}

def runtime_root() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent / 'iso_patcher_bundle'

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def patch_path(iso_path: str) -> Path:
    return runtime_root() / 'patch' / iso_path.lstrip('/').replace('/', os.sep)

def read_iso_member(iso: pycdlib.PyCdlib, iso_path: str) -> bytes:
    buffer = io.BytesIO()
    iso.get_file_from_iso_fp(buffer, iso_path=iso_path)
    return buffer.getvalue()

def sha256_iso_member(iso: pycdlib.PyCdlib, iso_path: str) -> str:
    digest = hashlib.sha256()
    with iso.open_file_from_iso(iso_path=iso_path) as file_fp:
        for block in iter(lambda: file_fp.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def sha256_iso_member_prefix(iso: pycdlib.PyCdlib, iso_path: str, length: int) -> str:
    digest = hashlib.sha256()
    remaining = length
    with iso.open_file_from_iso(iso_path=iso_path) as file_fp:
        while remaining:
            block = file_fp.read(min(8 * 1024 * 1024, remaining))
            if not block:
                raise ValueError(f'输出文件被截短：{iso_path}')
            digest.update(block)
            remaining -= len(block)
    return digest.hexdigest()

def sha256_raw_region(path: Path, offset: int, length: int) -> str:
    digest = hashlib.sha256()
    remaining = length
    with path.open('rb') as file_fp:
        file_fp.seek(offset)
        while remaining:
            block = file_fp.read(min(8 * 1024 * 1024, remaining))
            if not block:
                raise ValueError(f'ISO 原始数据区读取不完整：0x{offset:X}')
            digest.update(block)
            remaining -= len(block)
    return digest.hexdigest()

def verify_bundled_patch() -> None:
    for iso_path, relative_path in PATCH_FILES.items():
        file_path = patch_path(iso_path)
        if not file_path.is_file():
            raise FileNotFoundError(f'缺少补丁文件：{relative_path}')
        actual = sha256_bytes(file_path.read_bytes())
        expected = PATCH_SHA256[iso_path]
        if actual != expected:
            raise ValueError(f'补丁文件校验失败：{relative_path}')

def patch_iso(source: Path, output: Path, progress=None, log=None) -> None:
    if source.resolve() == output.resolve():
        raise ValueError('输出文件不能与原版 ISO 相同。')
    if output.exists():
        raise FileExistsError('输出文件已经存在，请选择一个新的文件名。')
    verify_bundled_patch()
    if log:
        log('正在打开原版 ISO……')
    created_output = False
    try:
        source_iso = pycdlib.PyCdlib()
        try:
            source_iso.open(str(source))
            source_volume_space = source_iso.pvd.space_size
            source_block_size = source_iso.pvd.logical_block_size()
            if source_block_size <= 0:
                raise ValueError('原版 ISO 的扇区大小无效。')
            protected_paths = ('/PSP_GAME/SYSDIR/BOOT.BIN', '/PSP_GAME/USRDIR/MOVIE.DAT', '/UMD_DATA.BIN')
            source_layout = {}
            for path in (*PATCH_FILES.keys(), *protected_paths):
                record = source_iso.get_record(iso_path=path)
                source_layout[path] = (record.extent_location(), record.data_length)
            patch_layout = {}
            for iso_path, relative_path in PATCH_FILES.items():
                record = source_iso.get_record(iso_path=iso_path)
                local_path = patch_path(iso_path)
                patch_length = local_path.stat().st_size
                if patch_length > record.data_length:
                    raise ValueError(f'汉化文件大于原版文件记录长度，不能安全原位写入：{relative_path}\n原版长度：{record.data_length}；汉化长度：{patch_length}')
                extent_offset = record.extent_location() * source_block_size
                allocated_length = (record.data_length + source_block_size - 1) // source_block_size * source_block_size
                if extent_offset + allocated_length > source.stat().st_size:
                    raise ValueError(f'ISO 文件数据区超出镜像范围：{relative_path}')
                patch_layout[iso_path] = {'extent_offset': extent_offset, 'recorded_length': record.data_length, 'patch_length': patch_length, 'allocated_length': allocated_length, 'tail_offset': extent_offset + patch_length, 'tail_length': allocated_length - patch_length}
            patch_spans = sorted(((layout['extent_offset'], layout['extent_offset'] + layout['allocated_length'], iso_path) for iso_path, layout in patch_layout.items()))
            for previous, current in zip(patch_spans, patch_spans[1:]):
                if previous[1] > current[0]:
                    raise ValueError(f'原版 ISO 中目标文件数据区重叠：{previous[2]} / {current[2]}')
            for iso_path, layout in patch_layout.items():
                for protected_path in protected_paths:
                    protected_lba, protected_length = source_layout[protected_path]
                    protected_start = protected_lba * source_block_size
                    protected_end = protected_start + (protected_length + source_block_size - 1) // source_block_size * source_block_size
                    patch_end = layout['extent_offset'] + layout['allocated_length']
                    if layout['extent_offset'] < protected_end and protected_start < patch_end:
                        raise ValueError(f'目标文件与受保护文件数据区重叠：{iso_path} / {protected_path}')
            for index, (iso_path, relative_path) in enumerate(PATCH_FILES.items(), 1):
                if log:
                    log(f'正在核对原版文件（{index}/3）：{relative_path}')
                source_bytes = read_iso_member(source_iso, iso_path)
                actual = sha256_bytes(source_bytes)
                expected = ORIGINAL_SHA256[iso_path]
                if actual != expected:
                    raise ValueError(f'原版文件与支持版本不一致：{relative_path}\n需要：{expected}\n实际：{actual}')
            if log:
                log('正在记录启动视频原始数据……')
            source_movie_hash = sha256_iso_member(source_iso, '/PSP_GAME/USRDIR/MOVIE.DAT')
        finally:
            source_iso.close()
        if log:
            log('正在保存原版资源尾部内容……')
        source_tail_hashes = {iso_path: sha256_raw_region(source, layout['tail_offset'], layout['tail_length']) for iso_path, layout in patch_layout.items()}
        if log:
            log('正在复制原版 ISO，以保留原始光盘布局……')
        output.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as input_fp, output.open('xb') as output_fp:
            created_output = True
            total = source.stat().st_size
            copied = 0
            while True:
                block = input_fp.read(8 * 1024 * 1024)
                if not block:
                    break
                output_fp.write(block)
                copied += len(block)
                if progress and total:
                    progress(copied * 70.0 / total)
            output_fp.flush()
            os.fsync(output_fp.fileno())
        if log:
            log('只覆盖三个文件的数据前缀，保留 ISO 文件长度记录和原有尾部……')
        with output.open('r+b') as output_fp:
            for index, (iso_path, relative_path) in enumerate(PATCH_FILES.items(), 1):
                if log:
                    log(f'写入原位置（{index}/3）：{relative_path}')
                local_path = patch_path(iso_path)
                output_fp.seek(patch_layout[iso_path]['extent_offset'])
                with local_path.open('rb') as patch_fp:
                    shutil.copyfileobj(patch_fp, output_fp, 8 * 1024 * 1024)
                if progress:
                    progress(70.0 + index * 5.0)
            output_fp.flush()
            os.fsync(output_fp.fileno())
        if log:
            log('正在检查输出 ISO 和原始视频位置……')
        check = pycdlib.PyCdlib()
        try:
            check.open(str(output))
            if output.stat().st_size != source.stat().st_size:
                raise ValueError('输出 ISO 大小改变，原始光盘布局未能保留。')
            if check.pvd.space_size != source_volume_space or check.pvd.logical_block_size() != source_block_size:
                raise ValueError('输出 ISO 的卷布局与原版不一致。')
            for path, expected_layout in source_layout.items():
                record = check.get_record(iso_path=path)
                actual_layout = (record.extent_location(), record.data_length)
                if actual_layout != expected_layout:
                    raise ValueError(f'原始文件位置或长度记录改变：{path}')
            for iso_path, relative_path in PATCH_FILES.items():
                expected = PATCH_SHA256[iso_path]
                actual = sha256_iso_member_prefix(check, iso_path, patch_layout[iso_path]['patch_length'])
                if actual != expected:
                    raise ValueError(f'输出 ISO 校验失败：{relative_path}')
                tail_hash = sha256_raw_region(output, patch_layout[iso_path]['tail_offset'], patch_layout[iso_path]['tail_length'])
                if tail_hash != source_tail_hashes[iso_path]:
                    raise ValueError(f'原版文件尾部内容改变：{relative_path}')
            movie_record = check.get_record(iso_path='/PSP_GAME/USRDIR/MOVIE.DAT')
            if movie_record.data_length != source_layout['/PSP_GAME/USRDIR/MOVIE.DAT'][1]:
                raise ValueError('MOVIE.DAT 长度改变。')
            output_movie_hash = sha256_iso_member(check, '/PSP_GAME/USRDIR/MOVIE.DAT')
            if output_movie_hash != source_movie_hash:
                raise ValueError('MOVIE.DAT 内容改变，输出 ISO 未能保留原始视频。')
        finally:
            check.close()
        if progress:
            progress(100.0)
        if log:
            log('完成：汉化文件已写入，原 ISO 文件记录、尾部内容和视频均保持不变。')
    except Exception:
        if created_output:
            try:
                output.unlink()
            except OSError:
                pass
        raise

class App:

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry('760x470')
        self.root.minsize(680, 430)
        self.events: queue.Queue = queue.Queue()
        self.running = False
        outer = ttk.Frame(root, padding=18)
        outer.pack(fill='both', expand=True)
        ttk.Label(outer, text=APP_TITLE, font=('Microsoft YaHei UI', 16, 'bold')).pack(anchor='w')
        ttk.Label(outer, text='选择原版 ISO 和输出位置，生成汉化 ISO。').pack(anchor='w', pady=(4, 16))
        self.source_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.source_entry = self.make_row(outer, '原版 ISO：', self.source_var, self.choose_source)
        self.make_row(outer, '输出 ISO：', self.output_var, self.choose_output)
        self.progress = ttk.Progressbar(outer, mode='determinate', maximum=100)
        self.progress.pack(fill='x', pady=(18, 6))
        self.status = tk.StringVar(value='等待选择文件。')
        ttk.Label(outer, textvariable=self.status).pack(anchor='w')
        self.log_box = tk.Text(outer, height=7, state='disabled', wrap='word')
        self.log_box.pack(fill='both', expand=True, pady=(10, 10))
        bottom = ttk.Frame(outer)
        bottom.pack(fill='x')
        self.start_button = ttk.Button(bottom, text='开始生成汉化 ISO', command=self.start)
        self.start_button.pack(side='right')
        ttk.Label(bottom, text='支持：ULJM06359 日版 1.01').pack(side='left')
        self.root.bind('<Control-Return>', lambda event: self.start())
        self.root.after(200, self.source_entry.focus_set)
        self.root.after(100, self.poll_events)

    def make_row(self, parent, label, variable, command):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=5)
        ttk.Label(row, text=label, width=11).pack(side='left')
        entry = ttk.Entry(row, textvariable=variable)
        entry.pack(side='left', fill='x', expand=True, padx=(0, 8))
        ttk.Button(row, text='浏览…', command=command).pack(side='right')
        return entry

    def choose_source(self):
        path = filedialog.askopenfilename(title='选择原版 ISO', filetypes=[('PSP ISO', '*.iso'), ('所有文件', '*.*')])
        if path:
            self.source_var.set(path)
            if not self.output_var.get():
                source = Path(path)
                self.output_var.set(str(source.with_name(source.stem + '_汉化.iso')))

    def choose_output(self):
        path = filedialog.asksaveasfilename(title='选择汉化版 ISO 输出路径', defaultextension='.iso', filetypes=[('ISO 文件', '*.iso'), ('所有文件', '*.*')])
        if path:
            self.output_var.set(path)

    def append_log(self, text):
        self.log_box.configure(state='normal')
        self.log_box.insert('end', text + '\n')
        self.log_box.see('end')
        self.log_box.configure(state='disabled')

    def start(self):
        if self.running:
            return
        source = Path(self.source_var.get().strip().strip('"'))
        output = Path(self.output_var.get().strip().strip('"'))
        if not source.is_file():
            messagebox.showerror(APP_TITLE, '请选择存在的原版 ISO 文件。')
            return
        if output.suffix.lower() != '.iso':
            messagebox.showerror(APP_TITLE, '输出文件请使用 .iso 扩展名。')
            return
        if output.exists():
            messagebox.showerror(APP_TITLE, '输出文件已经存在，请换一个文件名。')
            return
        self.running = True
        self.start_button.configure(state='disabled')
        self.progress.configure(value=0)
        self.status.set('准备中……')
        self.append_log('开始处理。原版 ISO 不会被修改。')

        def worker():
            try:
                patch_iso(source, output, progress=lambda value: self.events.put(('progress', value)), log=lambda text: self.events.put(('log', text)))
                self.events.put(('done', str(output)))
            except Exception as exc:
                self.events.put(('error', f'{exc}\n\n{traceback.format_exc()}'))
        threading.Thread(target=worker, daemon=True).start()

    def poll_events(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'progress':
                    self.progress.configure(value=value)
                    self.status.set(f'正在生成 ISO：{value:.1f}%')
                elif kind == 'log':
                    self.append_log(value)
                elif kind == 'done':
                    self.running = False
                    self.start_button.configure(state='normal')
                    self.status.set('已完成。')
                    self.append_log('输出文件：' + value)
                    messagebox.showinfo(APP_TITLE, '汉化 ISO 已生成并通过文件校验。\n\n' + value)
                elif kind == 'error':
                    self.running = False
                    self.start_button.configure(state='normal')
                    self.status.set('处理失败。')
                    self.append_log('失败：' + value.split('\n', 1)[0])
                    messagebox.showerror(APP_TITLE, value.split('\n\n', 1)[0])
        except queue.Empty:
            pass
        self.root.after(100, self.poll_events)

def main():
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use('vista')
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
if __name__ == '__main__':
    main()
