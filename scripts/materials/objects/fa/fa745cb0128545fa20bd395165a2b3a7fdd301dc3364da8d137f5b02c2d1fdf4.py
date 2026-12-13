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
import pycdlib
PAYLOAD_SHA256 = '0d25a1571ab2894881ef2fd659d4c01e5424c8582f576919d5d8970b53b164ac'
TITLE = "Solomon's Ring ～地之章～ 简体中文补丁 v1.0.1"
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
    if manifest['format'] != 'solomon-native-member-copy-xor-v2':
        raise ValueError('不支持的补丁格式。')
    for member in manifest['patch_members']:
        total = 0
        for op in member['operations']:
            if op[0] == 'Z':
                if len(op) != 2 or type(op[1]) is not int or op[1] <= 0:
                    raise ValueError('无效的补丁区间。')
                total += op[1]
                continue
            if op[0] not in ('C', 'X') or len(op) != (3 if op[0] == 'C' else 4):
                raise ValueError('无效的补丁指令。')
            if any((type(n) is not int or n < 0 for n in op[1:])) or not op[2]:
                raise ValueError('无效的补丁地址。')
            if op[1] + op[2] > member['source_size']:
                raise ValueError('补丁读取超出原文件范围。')
            if op[0] == 'X' and op[3] + op[2] > len(delta):
                raise ValueError('补丁差分读取越界。')
            total += op[2]
        if total != member['source_size'] or total != member['output_size']:
            raise ValueError('补丁输出长度异常。')
    return (manifest, delta)

def default_output(source):
    source = Path(source)
    return source.with_name(source.stem + '_简体中文.iso')

def iso_files(path):
    iso = pycdlib.PyCdlib()
    result, directories = ({}, [])
    try:
        iso.open(str(path))
        for root, dirs, files in iso.walk(iso_path='/'):
            directory = iso.get_record(iso_path=root)
            directories.append((directory.extent_location() * 2048, directory.data_length))
            for name in files:
                full = root.rstrip('/') + '/' + name
                record = iso.get_record(iso_path=full)
                if record.file_flags & 128 or record.file_unit_size or record.interleave_gap_size:
                    raise ValueError('此 ISO 使用不支持的分段或交错文件布局。')
                key = full.split(';')[0].casefold()
                if key in result:
                    raise ValueError('ISO 包含重复或有歧义的文件名。')
                start, length = (record.extent_location() * 2048, record.data_length)
                if start < 32768 or length < 0 or start + length > path.stat().st_size:
                    raise ValueError('ISO 文件范围无效或镜像已损坏。')
                result[key] = {'offset': start, 'size': length}
        protected = [(0, 32768)] + directories
        for descriptor in iso.pvds:
            protected.append((descriptor.extent_location() * 2048, 2048))
            for name in ('path_table_location_le', 'path_table_location_be'):
                lba = getattr(descriptor, name)
                protected.append((lba * 2048, descriptor.path_tbl_size))
        extents = sorted(((row['offset'], row['offset'] + row['size']) for row in result.values() if row['size']))
        if any((b > c for (a, b), (c, d) in zip(extents, extents[1:]))):
            raise ValueError('ISO 文件范围发生重叠。')
        for key in ('/psp_game/sysdir/eboot.bin', '/psp_game/usrdir/data.dat'):
            if key not in result:
                raise ValueError('ISO 缺少必需的游戏文件。')
            row = result[key]
            if any((row['offset'] < start + size and start < row['offset'] + row['size'] for start, size in protected)):
                raise ValueError('游戏文件与 ISO 目录或元数据范围重叠。')
        return result
    finally:
        if iso._initialized:
            iso.close()

def range_hash(stream, start, size):
    stream.seek(start)
    digest = hashlib.sha256()
    while size:
        raw = stream.read(min(size, BLOCK))
        if not raw:
            raise ValueError('读取 ISO 时遇到意外文件结尾。')
        digest.update(raw)
        size -= len(raw)
    return digest.hexdigest()

def apply_patch(source, target=None, notify=lambda fraction, text: None, payload=None):
    source = Path(source).resolve(strict=True)
    target = Path(target).resolve() if target else default_output(source)
    if str(source).casefold() == str(target).casefold() or target.exists():
        raise ValueError('请指定一个尚不存在的新 ISO 文件；不会覆盖原版或已有文件。')
    if target.suffix.lower() != '.iso' or not target.parent.is_dir():
        raise ValueError('输出位置必须是现有文件夹中的新 .iso 文件。')
    manifest, delta = load_payload(payload)
    before = source.stat()
    notify(0, '正在核对游戏版本与文件…')
    files = iso_files(source)
    expected = {row['path'].casefold(): row for row in manifest['source_files']}
    if set(files) != set(expected):
        raise ValueError('ISO 的游戏文件集合不匹配，请选择完整的 ULJM06204 日版原盘。')
    with source.open('rb') as original:
        for key, wanted in expected.items():
            actual = files[key]
            if actual['size'] != wanted['size'] or range_hash(original, actual['offset'], actual['size']) != wanted['sha256']:
                raise ValueError('游戏文件与支持的原版不一致：' + wanted['path'] + '\n已修改、已汉化或不同版本的文件不能直接套用此补丁。')
    temporary = target.with_name(target.name + '.' + uuid.uuid4().hex + '.partial')
    written = 0
    notify(0.15, '正在生成新的汉化 ISO…')
    try:
        with source.open('rb') as original, temporary.open('xb') as output:
            while True:
                raw = original.read(BLOCK)
                if not raw:
                    break
                output.write(raw)
                written += len(raw)
                notify(0.15 + 0.3 * written / before.st_size, '正在复制原版 ISO…')
            for index, member in enumerate(manifest['patch_members']):
                extent = files[member['path'].casefold()]['offset']
                output.seek(extent)
                digest = hashlib.sha256()
                for op in member['operations']:
                    kind = op[0]
                    length = op[1] if kind == 'Z' else op[2]
                    if kind != 'Z':
                        original.seek(extent + op[1])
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
                        offset += amount
                if digest.hexdigest() != member['output_sha256']:
                    raise ValueError('生成的游戏文件校验失败：' + member['path'])
                notify(0.5 + 0.2 * (index + 1) / len(manifest['patch_members']), '正在写入中文资源…')
            output.flush()
            os.fsync(output.fileno())
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('生成过程中原版文件被其他程序修改，请重试。')
        notify(0.8, '正在回读校验生成的 ISO…')
        if temporary.stat().st_size != before.st_size:
            raise ValueError('生成的镜像长度异常。')
        if iso_files(temporary) != files:
            raise ValueError('生成的 ISO 目录与原盘不一致。')
        regions = sorted(((files[m['path'].casefold()]['offset'], m['output_size'], m['output_sha256']) for m in manifest['patch_members']))
        src_hash, out_hash = (hashlib.sha256(), hashlib.sha256())
        with source.open('rb') as original, temporary.open('rb') as patched:
            cursor = 0
            for start, size, wanted in regions + [(before.st_size, 0, None)]:
                remaining = start - cursor
                while remaining:
                    amount = min(BLOCK, remaining)
                    a, b = (original.read(amount), patched.read(amount))
                    if len(a) != amount or a != b:
                        raise ValueError('补丁范围外的数据发生变化，校验失败。')
                    src_hash.update(a)
                    out_hash.update(b)
                    remaining -= amount
                check = hashlib.sha256()
                remaining = size
                while remaining:
                    amount = min(BLOCK, remaining)
                    a, b = (original.read(amount), patched.read(amount))
                    if len(a) != amount or len(b) != amount:
                        raise ValueError('镜像回读长度异常。')
                    src_hash.update(a)
                    out_hash.update(b)
                    check.update(b)
                    remaining -= amount
                if wanted and check.hexdigest() != wanted:
                    raise ValueError('生成后回读校验失败，请检查磁盘。')
                cursor = start + size
        os.rename(temporary, target)
    except Exception as exc:
        raise RuntimeError(f'{exc}\n未完成的临时输出保留于：{temporary}') from exc
    notify(1, '完成：原版已保留，新的汉化 ISO 已校验。')
    return {'source': str(source), 'output': str(target), 'source_sha256': src_hash.hexdigest(), 'output_sha256': out_hash.hexdigest(), 'bytes': written, 'file_content_compatibility_checked': True, 'outside_patch_ranges_identical': True, 'iso_member_locations': files, 'original_preserved': True, 'runtime_tested': False}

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
    parser.add_argument('--apply', nargs='+', metavar='ISO')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--gui-self-test', type=Path)
    args = parser.parse_args()
    if args.apply:
        if len(args.apply) not in (1, 2):
            parser.error('--apply 需要原版ISO，可选指定测试输出ISO。')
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
