"""Content-identified PSP patcher; the current ISO supplies every file position."""
from pathlib import Path
import argparse
import hashlib
import json
import queue
import sys
import threading
import zipfile
import zlib
from iso_files import ISOImage, canonical, BLOCK
TITLE = 'STARDUST LOVERS 简体中文补丁'
VERSION = '0.1.2'
FORMAT = 'SRXFD_PSP_FILE_XOR_ZLIB_V2'

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def payload_path():
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent / 'build/release_inputs')) / 'payload.zip'

def read_payload(path=None):
    with zipfile.ZipFile(path or payload_path()) as archive:
        require(archive.testzip() is None, '补丁内容校验失败。')
        names = archive.namelist()
        require(len(names) == len(set(names)), '补丁内存在重复项目。')
        manifest = json.loads(archive.read('manifest.json'))
        require(manifest['format'] == FORMAT, '补丁格式不匹配。')
        files = {r['path']: r for r in manifest['files']}
        require(len(files) == len(manifest['files']) and files, '补丁文件清单无效。')
        require(all((canonical(p) == p and r['size'] >= 0 for p, r in files.items())), '补丁文件路径无效。')
        previous, segments = ({}, [])
        expected = {'manifest.json'}
        for entry in manifest['segments']:
            file = entry['file']
            require(file in files, '差分缺少对应文件。')
            start, size = (entry['relative_offset'], entry['size'])
            require(0 <= previous.get(file, 0) <= start and size > 0 and (start + size <= files[file]['size']), '文件内差分范围无效。')
            previous[file] = start + size
            require(entry['payload'] not in expected, '差分项目重复。')
            expected.add(entry['payload'])
            blob = archive.read(entry['payload'])
            require(sha(blob) == entry['compressed_sha256'], '压缩差分校验失败。')
            delta = zlib.decompress(blob)
            require(len(delta) == size and sha(delta) == entry['xor_sha256'], '差分校验失败。')
            segments.append((entry, delta))
        require(set(names) == expected, '补丁项目清单不一致。')
    return (manifest, segments)

def validate_files(iso, manifest, target=False, progress=lambda p, text: None):
    expected = {r['path']: r for r in manifest['files']}
    missing, extra = (set(expected) - set(iso.files), set(iso.files) - set(expected))
    if missing or extra:
        detail = '缺少：' + '、'.join(sorted(missing)) if missing else '多出：' + '、'.join(sorted(extra))
        raise ValueError('ISO 内部文件清单不匹配。' + detail)
    for path, info in expected.items():
        require(iso.files[path]['size'] == info['size'], 'ISO 内部文件大小不匹配：' + path)
    total, done, results = (sum((r['size'] for r in expected.values())), 0, [])

    def tick(size):
        nonlocal done
        done += size
        progress(done / total if total else 1, '正在核对内部游戏文件……')
    for path in sorted(expected):
        digest = iso.digest(path, tick)
        wanted = expected[path]['target_sha256' if target else 'source_sha256']
        require(digest == wanted, ('汉化文件校验失败：' if target else 'ISO 内部文件内容不匹配：') + path)
        results.append({'path': path, 'size': expected[path]['size'], 'sha256': digest, 'spans': iso.files[path]['spans']})
    return results

def inspect_source(source, payload=None):
    manifest, _ = read_payload(payload)
    with ISOImage(source) as iso:
        files = validate_files(iso, manifest)
        return {'status': 'PASS_INTERNAL_FILES', 'iso_size': iso.size, 'files_checked': len(files), 'files': files, 'compatibility': 'internal file paths, sizes and SHA256; ISO size, padding, timestamps and LBAs are not identity checks'}

def transform(source, target, report=lambda value, text: None, payload=None):
    source, target = (Path(source).resolve(), Path(target).resolve())
    if source == target:
        raise ValueError('原版与输出文件必须使用不同路径。')
    if target.exists():
        raise FileExistsError('输出文件已经存在，请另选一个新文件名。')
    manifest, segments = read_payload(payload)
    with ISOImage(source) as original:
        report(0, '正在读取当前镜像的文件目录……')
        validated = validate_files(original, manifest, progress=lambda p, s: report(p * 25, s))
        physical_writes = []
        for entry, delta in segments:
            physical_writes.extend(original.slices(entry['file'], entry['relative_offset'], entry['size']))
        allowed = sorted(((p, p + n) for p, n in physical_writes))
        require(all((a[1] <= b[0] for a, b in zip(allowed, allowed[1:]))), '实际写入范围重叠。')
        original.stream.seek(0)
        with target.open('xb') as output:
            done = 0
            for block in iter(lambda: original.stream.read(BLOCK), b''):
                require(output.write(block) == len(block), '复制镜像失败。')
                done += len(block)
                report(25 + 35 * done / original.size, '正在复制当前镜像……')
        require(target.stat().st_size == original.size, '输出大小与输入镜像不一致。')
        with target.open('r+b') as output:
            for i, (entry, delta) in enumerate(segments):
                current = original.read(entry['file'], entry['relative_offset'], entry['size'], stream=output)
                require(sha(current) == entry['source_sha256'], '复制后的内部数据不匹配：' + entry['file'])
                edited = bytes((a ^ b for a, b in zip(current, delta)))
                require(sha(edited) == entry['target_sha256'], '汉化差分结果不匹配。')
                cursor = 0
                for physical, length in original.slices(entry['file'], entry['relative_offset'], entry['size']):
                    output.seek(physical)
                    require(output.write(edited[cursor:cursor + length]) == length, '写入汉化文件失败。')
                    cursor += length
                report(60 + 10 * (i + 1) / len(segments), '正在按实际文件位置写入汉化资源……')
            output.flush()
        with ISOImage(target) as patched:
            require(patched.files == original.files and patched.metadata == original.metadata, '输出镜像布局发生变化。')
            validate_files(patched, manifest, target=True, progress=lambda p, s: report(70 + p * 20, '正在核对汉化后的内部文件……'))
        digest, input_digest, outside, cursor = (hashlib.sha256(), hashlib.sha256(), 0, 0)
        original.stream.seek(0)
        with target.open('rb') as output:
            while True:
                a, b = (original.stream.read(BLOCK), output.read(BLOCK))
                require(len(a) == len(b), '输入输出镜像长度不一致。')
                if not a:
                    break
                input_digest.update(a)
                digest.update(b)
                left = 0
                for start, end in allowed:
                    lo, hi = (max(cursor, start), min(cursor + len(a), end))
                    if lo < hi:
                        require(a[left:lo - cursor] == b[left:lo - cursor], '差分以外的数据发生变化。')
                        outside += lo - cursor - left
                        left = hi - cursor
                require(a[left:] == b[left:], '差分以外的数据发生变化。')
                outside += len(a) - left
                cursor += len(a)
                report(90 + 10 * cursor / original.size, '正在检查镜像布局与未改动数据……')
        require(cursor == original.size, '输出镜像不完整。')
        report(100, '制作完成，内部文件和未改动数据均通过校验。')
        return {'output': str(target), 'size': original.size, 'sha256': digest.hexdigest(), 'input_sha256_informational_only': input_digest.hexdigest(), 'source_modified': False, 'verified_internal_files': len(validated), 'write_ranges': [{'offset': a, 'size': b - a} for a, b in allowed], 'outside_write_ranges_unchanged_bytes': outside, 'input_layout_preserved': True, 'whole_iso_hash_used_for_compatibility': False}

def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument('--apply', nargs=2, metavar=('SOURCE', 'OUTPUT'))
    parser.add_argument('--verify', metavar='SOURCE')
    parser.add_argument('--self-check', action='store_true')
    parser.add_argument('--result-json', type=Path)
    args = parser.parse_args()
    if not (args.apply or args.verify or args.self_check):
        gui()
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

def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root = tk.Tk()
    root.title(TITLE)
    root.geometry('760x390')
    root.minsize(700, 390)
    root.option_add('*Font', ('Microsoft YaHei UI', 10))
    frame = ttk.Frame(root, padding=22)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text=TITLE, font=('Microsoft YaHei UI', 16, 'bold')).grid(row=0, column=0, columnspan=3, sticky='w')
    ttk.Label(frame, text='PSP / ULJM-06007\u3000·\u3000v0.1.2 内部文件校验版').grid(row=1, column=0, columnspan=3, sticky='w', pady=(5, 20))
    original, target = (tk.StringVar(), tk.StringVar())
    ttk.Label(frame, text='日文原版 ISO').grid(row=2, column=0, sticky='w', padx=(0, 10))
    ttk.Entry(frame, textvariable=original).grid(row=2, column=1, sticky='ew')

    def browse_original():
        value = filedialog.askopenfilename(title='选择未修改的日文原版镜像', filetypes=[('PSP 镜像', '*.iso')])
        if value:
            original.set(value)
            p = Path(value)
            target.set(str(p.with_name(p.stem + '_简体中文_v0.1.2.iso')))
    ttk.Button(frame, text='选择…', command=browse_original).grid(row=2, column=2, padx=(10, 0))
    ttk.Label(frame, text='输出汉化 ISO').grid(row=3, column=0, sticky='w', pady=12)
    ttk.Entry(frame, textvariable=target).grid(row=3, column=1, sticky='ew')

    def browse_target():
        value = filedialog.asksaveasfilename(title='选择新的输出文件名', defaultextension='.iso', filetypes=[('PSP 镜像', '*.iso')])
        if value:
            target.set(value)
    ttk.Button(frame, text='选择…', command=browse_target).grid(row=3, column=2, padx=(10, 0))
    ttk.Label(frame, text='将生成新的汉化镜像；请预留与输入镜像大小相当的可用空间。\n按内部游戏文件核对版本，兼容不同大小、填充和文件位置。\n补丁未经过游戏运行实测，图片内文字保留原样。', foreground='#555555').grid(row=4, column=0, columnspan=3, sticky='w', pady=(4, 14))
    progress = ttk.Progressbar(frame, maximum=100)
    progress.grid(row=5, column=0, columnspan=3, sticky='ew')
    status = tk.StringVar(value='请选择原版镜像与新的输出位置；兼容不同镜像布局。')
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
if __name__ == '__main__':
    sys.exit(main())
