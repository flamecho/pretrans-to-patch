"""Version-locked ISO XOR patcher. Never modifies an input or existing output."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import queue
import sys
import threading
import zipfile
import zlib
TITLE = 'STARDUST LOVERS 简体中文补丁'
VERSION = '0.1.0'

def digest_file(path, progress=None):
    total = path.stat().st_size
    done = 0
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 << 20), b''):
            h.update(block)
            done += len(block)
            if progress:
                progress(done / total if total else 1)
    return h.hexdigest()

def payload_path():
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent / 'build/release_inputs')) / 'payload.zip'

def read_payload(path=None):
    path = path or payload_path()
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None, '补丁内容校验失败。'
        names = archive.namelist()
        assert len(names) == len(set(names)), '补丁中存在重复项目。'
        manifest = json.loads(archive.read('manifest.json'))
        assert manifest['format'] == 'SRXFD_PSP_XOR_ZLIB_V1'
        segments = []
        previous_end = 0
        expected_names = {'manifest.json'}
        for entry in manifest['segments']:
            assert entry['offset'] >= previous_end
            assert entry['offset'] + entry['size'] <= manifest['source_size']
            previous_end = entry['offset'] + entry['size']
            expected_names.add(entry['payload'])
            blob = archive.read(entry['payload'])
            assert hashlib.sha256(blob).hexdigest() == entry['compressed_sha256']
            delta = zlib.decompress(blob)
            assert len(delta) == entry['size']
            assert hashlib.sha256(delta).hexdigest() == entry['xor_sha256']
            segments.append((entry, delta))
        assert set(names) == expected_names
    return (manifest, segments)

def transform(source, target, report=lambda value, text: None, payload=None):
    source, target = (Path(source).resolve(), Path(target).resolve())
    if source == target:
        raise ValueError('原版与输出文件必须使用不同路径。')
    if target.exists():
        raise FileExistsError('输出文件已经存在，请另选一个新文件名。')
    manifest, segments = read_payload(payload)
    if source.stat().st_size != manifest['source_size']:
        raise ValueError('镜像大小不匹配，请选择本补丁支持的日文原版 ISO。')
    report(0, '正在核对原版镜像……')
    if digest_file(source, lambda p: report(p * 20, '正在核对原版镜像……')) != manifest['source_sha256']:
        raise ValueError('原版校验不匹配。请使用 ULJM-06007 对应的未修改日文原版 ISO，详见说明。')
    with source.open('rb') as original, target.open('xb') as output:
        done = 0
        for block in iter(lambda: original.read(8 << 20), b''):
            output.write(block)
            done += len(block)
            report(20 + 40 * done / manifest['source_size'], '正在复制镜像……')
    report(60, '正在写入汉化资源……')
    with target.open('r+b') as output:
        for i, (entry, delta) in enumerate(segments):
            output.seek(entry['offset'])
            current = output.read(entry['size'])
            if hashlib.sha256(current).hexdigest() != entry['source_sha256']:
                raise ValueError('复制后的原始数据校验失败；输出文件已保留，请重新制作。')
            translated = bytes((x ^ y for x, y in zip(current, delta)))
            assert hashlib.sha256(translated).hexdigest() == entry['target_sha256']
            output.seek(entry['offset'])
            assert output.write(translated) == entry['size']
            report(60 + 15 * (i + 1) / len(segments), '正在写入汉化资源……')
        output.flush()
    report(75, '正在检查输出镜像……')
    actual = digest_file(target, lambda p: report(75 + p * 25, '正在检查输出镜像……'))
    if actual != manifest['target_sha256']:
        raise ValueError('输出镜像未通过完整校验。原版未改动，输出文件已保留供排查。')
    report(100, '制作完成，输出镜像已通过完整校验。')
    return {'output': str(target), 'size': target.stat().st_size, 'sha256': actual, 'source_modified': False}

def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root = tk.Tk()
    root.title(TITLE)
    root.geometry('700x350')
    root.minsize(620, 350)
    root.option_add('*Font', ('Microsoft YaHei UI', 10))
    frame = ttk.Frame(root, padding=22)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text=TITLE, font=('Microsoft YaHei UI', 16, 'bold')).grid(row=0, column=0, columnspan=3, sticky='w')
    ttk.Label(frame, text='PSP / ULJM-06007\u3000·\u3000v0.1.0 静态验证版').grid(row=1, column=0, columnspan=3, sticky='w', pady=(5, 20))
    original, target = (tk.StringVar(), tk.StringVar())
    ttk.Label(frame, text='日文原版 ISO').grid(row=2, column=0, sticky='w', padx=(0, 10))
    ttk.Entry(frame, textvariable=original).grid(row=2, column=1, sticky='ew')

    def browse_original():
        value = filedialog.askopenfilename(title='选择未修改的日文原版镜像', filetypes=[('PSP 镜像', '*.iso')])
        if value:
            original.set(value)
            p = Path(value)
            target.set(str(p.with_name(p.stem + '_简体中文_v0.1.0.iso')))
    ttk.Button(frame, text='选择…', command=browse_original).grid(row=2, column=2, padx=(10, 0))
    ttk.Label(frame, text='输出汉化 ISO').grid(row=3, column=0, sticky='w', pady=12)
    ttk.Entry(frame, textvariable=target).grid(row=3, column=1, sticky='ew')

    def browse_target():
        value = filedialog.asksaveasfilename(title='选择新的输出文件名', defaultextension='.iso', filetypes=[('PSP 镜像', '*.iso')])
        if value:
            target.set(value)
    ttk.Button(frame, text='选择…', command=browse_target).grid(row=3, column=2, padx=(10, 0))
    ttk.Label(frame, text='将生成新的汉化镜像；请预留至少 1.6 GB 可用空间。\n补丁未经过游戏运行实测，图片内文字保留原样。', foreground='#555555').grid(row=4, column=0, columnspan=3, sticky='w', pady=(4, 14))
    progress = ttk.Progressbar(frame, maximum=100)
    progress.grid(row=5, column=0, columnspan=3, sticky='ew')
    status = tk.StringVar(value='请选择原版镜像与新的输出位置。')
    ttk.Label(frame, textvariable=status).grid(row=6, column=0, columnspan=3, sticky='w', pady=(8, 10))
    events = queue.Queue()
    busy = False

    def start():
        nonlocal busy
        if not original.get() or not target.get():
            messagebox.showinfo(TITLE, '请先选择原版镜像与输出位置。')
            return
        busy = True
        button.state(['disabled'])
        source_path, output_path = (original.get(), target.get())

        def work():
            try:
                result = transform(source_path, output_path, lambda p, s: events.put(('progress', p, s)))
                events.put(('success', result))
            except Exception as exc:
                events.put(('failure', str(exc)))
        threading.Thread(target=work, daemon=True).start()
    button = ttk.Button(frame, text='制作汉化镜像', command=start)
    button.grid(row=7, column=0, columnspan=3, sticky='e')
    frame.columnconfigure(1, weight=1)

    def poll():
        nonlocal busy
        while True:
            try:
                event = events.get_nowait()
            except queue.Empty:
                break
            if event[0] == 'progress':
                progress['value'], value = event[1:]
                status.set(value)
            else:
                busy = False
                button.state(['!disabled'])
                if event[0] == 'success':
                    messagebox.showinfo(TITLE, '汉化镜像制作完成：\n' + event[1]['output'] + '\n\n完整校验已通过。')
                else:
                    status.set('未完成，请查看提示。')
                    messagebox.showerror(TITLE, event[1])
        root.after(100, poll)

    def close():
        if busy:
            messagebox.showinfo(TITLE, '正在制作镜像，请等待检查结束。')
        else:
            root.destroy()
    root.protocol('WM_DELETE_WINDOW', close)
    root.after(100, poll)
    root.mainloop()

def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument('--apply', nargs=2, metavar=('SOURCE', 'OUTPUT'))
    parser.add_argument('--self-check', action='store_true')
    options = parser.parse_args()
    if options.self_check:
        manifest, segments = read_payload()
        result = {'status': 'PASS_EMBEDDED_PAYLOAD', 'segments': len(segments), 'source_sha256': manifest['source_sha256'], 'target_sha256': manifest['target_sha256']}
        if sys.stdout:
            print(json.dumps(result, ensure_ascii=False))
        return
    if options.apply:
        result = transform(*options.apply)
        if sys.stdout:
            print(json.dumps(result, ensure_ascii=False))
        return
    gui()
if __name__ == '__main__':
    main()
