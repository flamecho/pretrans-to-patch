"""Source-locked native ISO delta patcher. Original inputs are read-only."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import queue
import sys
import threading
import uuid
import zipfile
PAYLOAD_SHA256 = '211a22dd270a930a5b755a9fa01f2474384e38d90a554cec908503b2609a0af0'
TITLE = "Solomon's Ring ～地之章～ 简体中文补丁 v1.0.0"
BLOCK = 4 * 1024 * 1024

def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(BLOCK), b''):
            h.update(block)
    return h.hexdigest()

def payload_path():
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / 'patch.srd'

def load_payload(path=None):
    blob = (Path(path) if path else payload_path()).read_bytes()
    if hashlib.sha256(blob).hexdigest() != PAYLOAD_SHA256:
        raise ValueError('补丁数据校验失败，请重新解压下载的完整补丁。')
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        if sorted(package.namelist()) != ['delta.bin', 'manifest.json'] or package.testzip():
            raise ValueError('补丁内部文件异常。')
        manifest = json.loads(package.read('manifest.json'))
        delta = package.read('delta.bin')
    if hashlib.sha256(delta).hexdigest() != manifest['delta_sha256']:
        raise ValueError('差分数据校验失败。')
    total = 0
    for op in manifest['operations']:
        if op[0] == 'Z':
            if len(op) != 2 or type(op[1]) is not int or op[1] <= 0:
                raise ValueError('无效的补丁区间。')
            total += op[1]
            continue
        if op[0] not in ('C', 'X') or len(op) != (3 if op[0] == 'C' else 4):
            raise ValueError('无效的补丁指令。')
        if any((type(n) is not int or n < 0 for n in op[1:])) or not op[2]:
            raise ValueError('无效的补丁地址。')
        if op[1] + op[2] > manifest['source_size']:
            raise ValueError('补丁读取超出原版范围。')
        if op[0] == 'X' and op[3] + op[2] > len(delta):
            raise ValueError('补丁差分读取越界。')
        total += op[2]
    if total != manifest['output_size']:
        raise ValueError('补丁输出长度异常。')
    return (manifest, delta)

def apply_patch(source, target, notify=lambda fraction, text: None, payload=None):
    source, target = (Path(source).resolve(strict=True), Path(target).resolve())
    if str(source).casefold() == str(target).casefold() or target.exists():
        raise ValueError('请指定一个尚不存在的新 ISO 文件；不会覆盖原版或已有文件。')
    if target.suffix.lower() != '.iso' or not target.parent.is_dir():
        raise ValueError('输出位置必须是现有文件夹中的新 .iso 文件。')
    manifest, delta = load_payload(payload)
    before = source.stat()
    if before.st_size != manifest['source_size']:
        raise ValueError('原版 ISO 大小不匹配。仅支持 ULJM06204、356909056 字节的对应日版原盘。')
    notify(0, '正在校验原版 ISO…')
    if sha_file(source) != manifest['source_sha256']:
        raise ValueError('原版 ISO 的 SHA-256 不匹配。请使用未修改、未修剪的对应日版 ISO。')
    temporary = target.with_name(target.name + '.' + uuid.uuid4().hex + '.partial')
    digest, written = (hashlib.sha256(), 0)
    notify(0.15, '正在生成新的汉化 ISO…')
    try:
        with source.open('rb') as original, temporary.open('xb') as output:
            for op in manifest['operations']:
                kind = op[0]
                length = op[1] if kind == 'Z' else op[2]
                if kind != 'Z':
                    original.seek(op[1])
                offset = 0
                while offset < length:
                    amount = min(BLOCK, length - offset)
                    raw = bytes(amount) if kind == 'Z' else original.read(amount)
                    if len(raw) != amount:
                        raise ValueError('读取原版 ISO 时遇到意外文件结尾。')
                    if kind == 'X':
                        mask = delta[op[3] + offset:op[3] + offset + amount]
                        raw = bytes((a ^ b for a, b in zip(raw, mask)))
                    output.write(raw)
                    digest.update(raw)
                    written += amount
                    offset += amount
                notify(0.15 + 0.7 * written / manifest['output_size'], '正在生成新的汉化 ISO…')
            output.flush()
            os.fsync(output.fileno())
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('生成过程中原版文件被其他程序修改，请重试。')
        if digest.hexdigest() != manifest['output_sha256']:
            raise ValueError('生成内容与预期汉化版本不一致。')
        notify(0.9, '正在回读校验生成的 ISO…')
        if sha_file(temporary) != manifest['output_sha256']:
            raise ValueError('生成后回读校验失败，请检查磁盘。')
        os.rename(temporary, target)
    except Exception as exc:
        raise RuntimeError(f'{exc}\n未完成的临时输出保留于：{temporary}') from exc
    notify(1, '完成：原版已保留，新的汉化 ISO 已校验。')
    return {'source': str(source), 'output': str(target), 'output_sha256': digest.hexdigest(), 'bytes': written, 'original_preserved': True, 'runtime_tested': False}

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
    ttk.Label(frame, text='选择日版原盘 ULJM06204，生成一个新的汉化 ISO。原版文件会保留。', padding=(0, 10, 0, 14)).pack(anchor='w')
    source, target = (tk.StringVar(), tk.StringVar())
    buttons = []

    def choose_source():
        value = filedialog.askopenfilename(title='选择未修改的日版 ISO', filetypes=[('PSP ISO', '*.iso')])
        if value:
            source.set(value)
            target.set(str(Path(value).with_name('Solomon_Ring_Earth_SC_v1.0.0.iso')))

    def choose_target():
        value = filedialog.asksaveasfilename(title='选择新的汉化 ISO 保存位置', defaultextension='.iso', initialfile='Solomon_Ring_Earth_SC_v1.0.0.iso', filetypes=[('PSP ISO', '*.iso')])
        if value:
            target.set(value)
    for label, variable, command in (('原版 ISO', source, choose_source), ('输出 ISO', target, choose_target)):
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=5)
        ttk.Label(row, text=label, width=10).pack(side='left')
        ttk.Entry(row, textvariable=variable).pack(side='left', fill='x', expand=True, padx=(0, 8))
        button = ttk.Button(row, text='浏览…', command=command)
        button.pack(side='right')
        buttons.append(button)
    status = tk.StringVar(value='支持的原版大小：356,909,056 字节。生成时自动核对完整 SHA-256。')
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
                result = apply_patch(selected_source, selected_target, lambda n, t: events.put(('progress', (n, t))))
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
            assert root.winfo_ismapped()
            assert all((b.winfo_ismapped() for b in buttons))
            assert all((b.winfo_rootx() + b.winfo_width() <= root.winfo_rootx() + root.winfo_width() for b in buttons))
            assert all((b.winfo_rooty() + b.winfo_height() <= root.winfo_rooty() + root.winfo_height() for b in buttons))
            Path(probe_report).write_text(json.dumps({'title': root.title(), 'mapped': True, 'client_size': [root.winfo_width(), root.winfo_height()], 'visible_buttons': len(buttons), 'payload_checked': bool(load_payload()), 'game_launched': False}, ensure_ascii=False, indent=2), encoding='utf-8')
            root.destroy()
        root.after(1200, probe)
    root.mainloop()

def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument('--apply', nargs=2, metavar=('SOURCE_ISO', 'NEW_ISO'))
    parser.add_argument('--report', type=Path)
    parser.add_argument('--gui-self-test', type=Path)
    args = parser.parse_args()
    if args.apply:
        try:
            result = apply_patch(*args.apply)
        except Exception as exc:
            result = {'error': str(exc)}
            if args.report:
                args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
            return 1
        if args.report:
            args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        return 0
    gui(args.gui_self_test)
    return 0
if __name__ == '__main__':
    sys.exit(main())
