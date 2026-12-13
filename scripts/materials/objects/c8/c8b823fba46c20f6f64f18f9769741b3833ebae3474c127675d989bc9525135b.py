"""Title-bound orchestration around the accepted, unchanged PSP patcher template.

This file never launches a game or an emulator and never deletes fixtures.
The native replacement hashes must be supplied by the project owner first.
"""
from __future__ import annotations
import _ptp_source_config_b76081052e as _ptp_config
import argparse
from datetime import datetime
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import pycdlib
OWN = Path(__file__).resolve().parent
WORK = OWN.parent
REPORT_BASE = Path(_ptp_config.value('input_8e8c1742d8'))
REPORT = REPORT_BASE
ROOT_REPORT = REPORT.parent
SKILL = Path(_ptp_config.value('input_a563ffdcc0'))
TEMPLATE = SKILL / 'assets/psp-iso-patcher-template'
PROJECT = OWN / 'project'
REVISION = ''
FIXTURES = OWN / 'fixtures'
EXE_NAME = 'Solomon_Ring_Water_SC_Patcher.exe'
TITLE = "Solomon's Ring ～水之章～ 简体中文补丁"
BLOCK = 8 << 20

def sha_file(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def save(name, value):
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def select_revision(revision):
    """Retain every prior project, EXE and evidence set when wording changes."""
    global PROJECT, REPORT, REVISION
    if not revision:
        return
    assert re.fullmatch('r[0-9]+', revision), 'Use a plain local revision such as r3'
    REVISION = revision
    PROJECT = OWN / ('project_' + revision)
    REPORT = REPORT_BASE / revision
    REPORT.mkdir(parents=True, exist_ok=True)
    for name in ('prepared-fixtures.json', 'template-source-manifest.json'):
        original, target = (REPORT_BASE / name, REPORT / name)
        if target.exists():
            assert target.read_bytes() == original.read_bytes()
        else:
            shutil.copy2(original, target)

def progress(text):
    REPORT.mkdir(parents=True, exist_ok=True)
    with (REPORT / 'progress.md').open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} [水之章交付] {text}\n")

def helper(name):
    path = SKILL / 'scripts' / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def run_exe(exe, arguments, label, expect_success=True):
    report = REPORT / (label + '.json')
    assert not report.exists(), f'Retain prior evidence; choose a new label: {report}'
    process = subprocess.run([str(exe), *map(str, arguments), '--result-json', str(report)], timeout=600)
    result = load(report)
    assert (process.returncode == 0) == expect_success, (label, process.returncode, result)
    assert (result.get('status') == 'FAIL') != expect_success, (label, result)
    return result

def iso_inventory(path):
    """Independent filesystem reader: do not import the patcher's ISOImage."""
    image = pycdlib.PyCdlib()
    image.open(str(path))
    result = {}
    try:
        for root, _, files in image.walk(iso_path='/'):
            for name in files:
                actual = root.rstrip('/') + '/' + name
                key = actual.rsplit(';', 1)[0].upper()
                record = image.get_record(iso_path=actual)
                digest = hashlib.sha256()

                class HashSink:
                    size = 0

                    def write(self, data):
                        digest.update(data)
                        self.size += len(data)
                        return len(data)
                sink = HashSink()
                image.get_file_from_iso_fp(sink, iso_path=actual, blocksize=BLOCK)
                assert key not in result
                result[key] = {'size': sink.size, 'sha256': digest.hexdigest(), 'actual_path': actual, 'lba': record.extent_location()}
    finally:
        image.close()
    return result

class RawRange(io.RawIOBase):
    """Independent handle into a proven contiguous original ISO extent."""

    def __init__(self, path, offset, size):
        super().__init__()
        self.stream = Path(path).open('rb')
        self.offset, self.size, self.position = (offset, size, 0)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        position = offset if whence == 0 else self.position + offset if whence == 1 else self.size + offset
        if position < 0:
            raise ValueError('Negative fixture input seek')
        self.position = position
        return position

    def read(self, size=-1):
        size = self.size - self.position if size < 0 else min(size, max(0, self.size - self.position))
        self.stream.seek(self.offset + self.position)
        data = self.stream.read(size)
        self.position += len(data)
        return data

    def close(self):
        self.stream.close()
        super().close()

def make_alternate(source, inventory, output):
    assert not output.exists()
    image = pycdlib.PyCdlib()
    image.new(interchange_level=4, vol_ident='WATER_PRIVATE_LAYOUT_TEST')
    directories = set()
    for key in inventory:
        parent = Path(key).parent.as_posix()
        while parent != '/':
            directories.add(parent)
            parent = Path(parent).parent.as_posix()
    for directory in sorted(directories, key=lambda value: (value.count('/'), value)):
        image.add_directory(iso_path=directory)
    handles = []
    try:
        for key in sorted(inventory, reverse=True):
            row = inventory[key]
            handle = RawRange(source, row['lba'] * 2048, row['size'])
            handles.append(handle)
            image.add_fp(handle, row['size'], iso_path=key + ';1')
        image.write(str(output))
    finally:
        image.close()
        for handle in handles:
            handle.close()
    with output.open('ab') as stream:
        stream.write(b'WATER_LAYOUT_PADDING_NOT_GAME_DATA' * 79)

def make_small_fixture(path, keys):
    image = pycdlib.PyCdlib()
    image.new(interchange_level=4, vol_ident='WATER_NEGATIVE_TEST')
    directories = set()
    for key in keys:
        parent = Path(key).parent.as_posix()
        while parent != '/':
            directories.add(parent)
            parent = Path(parent).parent.as_posix()
    for directory in sorted(directories, key=lambda value: (value.count('/'), value)):
        image.add_directory(iso_path=directory)
    handles = []
    for key in keys:
        handle = io.BytesIO(b'NOT_GAME_CONTENT')
        handles.append(handle)
        image.add_fp(handle, len(handle.getvalue()), iso_path=key + ';1')
    image.write(str(path))
    image.close()

def directory_record_location(path, iso_path):
    image = pycdlib.PyCdlib()
    image.open(str(path))
    try:
        entry = image.get_record(iso_path=iso_path)
        parent = entry.parent.extent_location() * 2048
        name = entry.file_identifier()
    finally:
        image.close()
    with Path(path).open('rb') as stream:
        stream.seek(parent)
        raw = bytearray(stream.read(2048))
    position = 0
    while position < len(raw):
        length = raw[position]
        if not length:
            break
        if raw[position + 33:position + 33 + raw[position + 32]] == name:
            return (parent, position, raw)
        position += length
    raise AssertionError((path, iso_path, 'directory record not found'))

def split_relocate(path, iso_path, split):
    """Put a real file boundary inside a changed segment and relocate part two."""
    parent, position, directory = directory_record_location(path, iso_path)
    length = directory[position]
    first = bytearray(directory[position:position + length])
    second = bytearray(first)
    old_start = int.from_bytes(first[2:6], 'little') * 2048
    old_size = int.from_bytes(first[10:14], 'little')
    assert 0 < split < old_size and split % 2048 == 0
    assert not any(directory[-length:]), 'Need room for a second directory record'
    with Path(path).open('r+b') as stream:
        stream.seek(old_start + split)
        tail = stream.read(old_size - split)
        assert len(tail) == old_size - split
        stream.seek(0, 2)
        offset = (stream.tell() + 2047) // 2048 * 2048
        stream.write(bytes(offset - stream.tell()))
        stream.write(tail)
        final_size = stream.tell()
        stream.write(bytes(-final_size % 2048))
        final_size = stream.tell()
        first[25] |= 128
        first[10:18] = struct.pack('<I', split) + struct.pack('>I', split)
        second[2:10] = struct.pack('<I', offset // 2048) + struct.pack('>I', offset // 2048)
        second[10:18] = struct.pack('<I', old_size - split) + struct.pack('>I', old_size - split)
        directory = directory[:position] + first + second + directory[position + length:-length]
        stream.seek(parent)
        stream.write(directory)
        for sector in range(16, 272):
            stream.seek(sector * 2048)
            block = bytearray(stream.read(2048))
            assert block[1:6] == b'CD001'
            if block[0] == 255:
                break
            if block[0] in (1, 2):
                block[80:88] = struct.pack('<I', final_size // 2048) + struct.pack('>I', final_size // 2048)
                stream.seek(sector * 2048)
                stream.write(block)
    return {'path': str(path), 'file': iso_path, 'split_logical_offset': split, 'first_physical': old_start, 'second_physical': offset, 'second_size': old_size - split}

def expected_ranges(source, manifest):
    """Independent pycdlib mapping, including its native multi-extent record list."""
    image = pycdlib.PyCdlib()
    image.open(str(source))
    mapping = {}
    try:
        for root, _, names in image.walk(iso_path='/'):
            for name in names:
                full = root.rstrip('/') + '/' + name
                key = full.rsplit(';', 1)[0].upper()
                record = image.get_record(iso_path=full)
                records = [record]
                if record.data_continuation is not None:
                    continuation = record.data_continuation
                    while continuation is not None:
                        records.append(continuation)
                        continuation = continuation.data_continuation
                cursor, spans = (0, [])
                for part in records:
                    spans.append({'logical': cursor, 'offset': part.extent_location() * 2048, 'size': part.data_length})
                    cursor += part.data_length
                mapping[key] = spans
    finally:
        image.close()
    ranges = []
    for segment in manifest['segments']:
        begin = segment['relative_offset']
        end = begin + segment['size']
        total = 0
        for span in mapping[segment['file']]:
            left, right = (max(begin, span['logical']), min(end, span['logical'] + span['size']))
            if left < right:
                ranges.append({'offset': span['offset'] + left - span['logical'], 'size': right - left})
                total += right - left
        assert total == segment['size'], (segment, total)
    return sorted(ranges, key=lambda row: row['offset'])

def independent_check(source, output, manifest, result, label):
    inventory = iso_inventory(output)
    expected = {row['path']: row for row in manifest['files']}
    assert set(inventory) == set(expected)
    for key, row in inventory.items():
        assert row['sha256'] == expected[key]['target_sha256'], key
        assert row['size'] == expected[key]['size'], key
    regions = expected_ranges(source, manifest)
    assert regions == result['write_ranges'], 'Independent physical mapping disagrees'
    assert source.stat().st_size == output.stat().st_size
    cursor = outside = 0
    with source.open('rb') as before, output.open('rb') as after:
        while (a := before.read(BLOCK)):
            b = after.read(len(a))
            assert len(a) == len(b)
            left = 0
            for region in regions:
                low = max(cursor, region['offset'])
                high = min(cursor + len(a), region['offset'] + region['size'])
                if low < high:
                    assert a[left:low - cursor] == b[left:low - cursor]
                    outside += low - cursor - left
                    left = high - cursor
            assert a[left:] == b[left:]
            outside += len(a) - left
            cursor += len(a)
    report = {'status': 'PASS', 'source': str(source), 'output': str(output), 'source_sha256': sha_file(source), 'output_sha256': sha_file(output), 'files': inventory, 'independent_pycdlib_ranges': regions, 'outside_write_ranges_unchanged_bytes': outside, 'runtime_tested': False}
    save(label + '-independent.json', report)
    return report

def prepare():
    FIXTURES.mkdir(parents=True, exist_ok=True)
    intake = load(ROOT_REPORT / 'source-intake.json')
    source = Path(intake['iso']['path'])
    assert sha_file(source) == intake['iso']['sha256']
    inventory = iso_inventory(source)
    assert len(inventory) == len(intake['iso_members']) == 12
    alternate = FIXTURES / 'different_layout_and_size.iso'
    make_alternate(source, inventory, alternate)
    reread = iso_inventory(alternate)
    assert {k: (v['size'], v['sha256']) for k, v in inventory.items()} == {k: (v['size'], v['sha256']) for k, v in reread.items()}
    assert alternate.stat().st_size != source.stat().st_size
    assert any((row['lba'] != reread[key]['lba'] for key, row in inventory.items()))
    save('prepared-fixtures.json', {'source': str(source), 'source_sha256': sha_file(source), 'alternate': str(alternate), 'alternate_sha256': sha_file(alternate), 'alternate_bytes': alternate.stat().st_size, 'same_internal_files': True, 'inventory': inventory, 'alternate_inventory': reread, 'runtime_tested': False})
    progress('原盘12文件以pycdlib独立清点；已生成同内容但不同文件位置、整盘大小与填充的隔离ISO，并逐文件SHA回读一致。正式差分仍等待native定稿。')

def build(approval):
    allowed = load(approval)
    template_manifest = load(REPORT / 'template-source-manifest.json')
    for name, expected in template_manifest['files'].items():
        actual = TEMPLATE / name
        assert actual.stat().st_size == expected['size'] and sha_file(actual) == expected['sha256'], (name, 'Template changed after core test')
    replacement_root = OWN / ('replacements' + ('_' + REVISION if REVISION else ''))
    assert not replacement_root.exists() and (not PROJECT.exists())
    for relative, expected in allowed['replacements'].items():
        source = Path(expected['path'])
        assert source.stat().st_size == expected['size'] and sha_file(source) == expected['sha256']
        target = replacement_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        assert sha_file(target) == expected['sha256']
    intake = load(ROOT_REPORT / 'source-intake.json')
    subprocess.run([sys.executable, '-X', 'utf8', str(TEMPLATE / 'build_payload.py'), '--source-iso', intake['iso']['path'], '--replacements', str(replacement_root), '--project', str(PROJECT), '--title', TITLE, '--disc-id', 'ULJM06203', '--version', '1.0.0'], check=True)
    subprocess.run([sys.executable, '-X', 'utf8', str(PROJECT / 'build_windows.py'), '--name', EXE_NAME[:-4]], check=True)
    exe = PROJECT / 'dist' / EXE_NAME
    embedded = helper('verify_pyinstaller_payloads').verify(exe, load(PROJECT / 'pyinstaller_check_manifest.json'))
    save('exe-embedded.json', embedded)
    run_exe(exe, ['--self-check'], 'exe-self-check')
    gui = REPORT / 'exe-gui.json'
    subprocess.run([str(exe), '--gui-self-test', str(gui)], check=True, timeout=60)
    probe = load(gui)
    assert probe['mapped'] and probe['all_widgets_fit'] and (probe['title'] == TITLE)
    assert probe['buttons'] == ['浏览…', '生成汉化 ISO'] and probe['payload_checked']
    save('native-input-freeze.json', allowed)
    progress('已以冻结hash的本作native资源生成固定模板差分和Windows工具；EXE内嵌差分/配置、实际可见窗口及正常关闭通过。正在验证当前原盘和不同布局ISO。')

def verify(exe=None, label='candidate'):
    exe = Path(exe or PROJECT / 'dist' / EXE_NAME)
    manifest = load(PROJECT / 'manifest.json')
    fixtures = load(REPORT / 'prepared-fixtures.json')
    source, alternate = (Path(fixtures['source']), Path(fixtures['alternate']))
    multi = FIXTURES / 'relocated_multi_extent.iso'
    if not multi.exists():
        shutil.copy2(alternate, multi)
        segment = next((row for row in manifest['segments'] if row['file'] == '/PSP_GAME/SYSDIR/EBOOT.BIN' and row['size'] > 8192))
        split = (segment['relative_offset'] + 4095) // 2048 * 2048
        assert segment['relative_offset'] < split < segment['relative_offset'] + segment['size']
        info = split_relocate(multi, '/PSP_GAME/SYSDIR/EBOOT.BIN;1', split)
        info['segment'] = segment
        save('multi-fixture.json', info)
        assert {k: (v['size'], v['sha256']) for k, v in iso_inventory(multi).items()} == {k: (v['size'], v['sha256']) for k, v in fixtures['inventory'].items()}
    results = []
    for name, original in (('canonical', source), ('alternate', alternate), ('multi', multi)):
        output_dir = OWN / (label + '_outputs' + ('_' + REVISION if REVISION else ''))
        output_dir.mkdir(exist_ok=True)
        output = output_dir / (original.stem + '_简体中文.iso')
        before = sha_file(original)
        result = run_exe(exe, ['--apply', original, output], label + '-' + name + '-application')
        independent = independent_check(original, output, manifest, result, label + '-' + name)
        assert sha_file(original) == before
        if name == 'multi':
            assert len(result['write_ranges']) == len(manifest['segments']) + 1
        results.append({'case': name, 'output': str(output), 'sha256': independent['output_sha256'], 'physical_ranges': len(result['write_ranges']), 'independent_all_files_and_outside_bytes_pass': True})
        progress(f'{label}实际EXE {name}布局应用及pycdlib独立回读通过；源盘保留，差分范围外字节完全相等。')
    save(label + '-all-layouts.json', {'status': 'PASS', 'exe': str(exe), 'exe_sha256': sha_file(exe), 'cases': results, 'runtime_tested': False, 'game_launched': False})

def negatives(exe=None, label='candidate'):
    exe = Path(exe or PROJECT / 'dist' / EXE_NAME)
    fixtures = load(REPORT / 'prepared-fixtures.json')
    source = Path(fixtures['source'])
    keys = sorted(fixtures['inventory'])
    negative_root = FIXTURES / (label + '_negatives' + ('_' + REVISION if REVISION else ''))
    negative_root.mkdir(exist_ok=False)
    before = sha_file(source)
    cases = []

    def reject(name, arguments):
        row = run_exe(exe, arguments, label + '-reject-' + name, expect_success=False)
        cases.append({'case': name, 'error': row['error']})
    reject('same_path', ['--apply', source, source])
    existing = negative_root / 'existing_output.iso'
    existing.write_bytes(b'PRESERVE_EXISTING')
    reject('existing_output', ['--apply', source, existing])
    assert existing.read_bytes() == b'PRESERVE_EXISTING'
    corrupted = negative_root / 'corrupted_same_size.iso'
    shutil.copy2(source, corrupted)
    with corrupted.open('r+b') as stream:
        stream.seek(fixtures['inventory']['/UMD_DATA.BIN']['lba'] * 2048)
        original = stream.read(1)
        stream.seek(-1, 1)
        stream.write(bytes([original[0] ^ 1]))
    reject('same_size_byte_corruption', ['--verify', corrupted])
    for name, selected in (('missing_file', keys[1:]), ('extra_file', keys + ['/EXTRA.BIN'])):
        path = negative_root / (name + '.iso')
        make_small_fixture(path, selected)
        reject(name, ['--verify', path])
    small = negative_root / 'valid_small.iso'
    make_small_fixture(small, keys)
    malformed = negative_root / 'malformed_endian.iso'
    shutil.copy2(small, malformed)
    with malformed.open('r+b') as stream:
        stream.seek(16 * 2048 + 130)
        stream.write(b'\x00\x00')
    reject('malformed_endian', ['--verify', malformed])
    truncated = negative_root / 'truncated.iso'
    with source.open('rb') as stream:
        truncated.write_bytes(stream.read(32768))
    reject('truncated_iso', ['--verify', truncated])
    overlap = negative_root / 'overlapping_extents.iso'
    shutil.copy2(small, overlap)
    parent, position, directory = directory_record_location(overlap, '/PSP_GAME/SYSDIR/EBOOT.BIN;1')
    image = pycdlib.PyCdlib()
    image.open(str(overlap))
    other = image.get_record(iso_path='/UMD_DATA.BIN;1').extent_location()
    image.close()
    directory[position + 2:position + 10] = struct.pack('<I', other) + struct.pack('>I', other)
    with overlap.open('r+b') as stream:
        stream.seek(parent)
        stream.write(directory)
    reject('overlapping_extents', ['--verify', overlap])
    assert sha_file(source) == before
    save(label + '-negative-cases.json', {'status': 'PASS', 'cases': cases, 'original_preserved': True, 'runtime_tested': False})
    progress('实际EXE拒绝八类反例：相同输入输出、已有输出、同大小字节损坏、缺失/额外文件、双字节序损坏、截断、重叠extents；原盘和已有输出保留。')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'build', 'verify', 'negatives'))
    parser.add_argument('--approval', type=Path)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--label', default='candidate')
    parser.add_argument('--revision', default='')
    args = parser.parse_args()
    select_revision(args.revision)
    if args.action == 'prepare':
        prepare()
    elif args.action == 'build':
        if not args.approval:
            parser.error('build requires explicit final native-input approval JSON')
        build(args.approval)
    elif args.action == 'verify':
        verify(args.exe, args.label)
    else:
        negatives(args.exe, args.label)
if __name__ == '__main__':
    main()
