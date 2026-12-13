"""Independent ISO fixtures/readback for the actual two-title PSP patchers."""
import argparse
from contextlib import ExitStack
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
import pycdlib
from iso_files import ISOImage
from task_support import REPORT, WORK, save, stage
SECTOR = 2048
FORMAT = 'PSP_ISO_FILE_COPY_ZLIB_V2'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def independent_key(path):
    return '/' + '/'.join((re.sub(';\\d+$', '', part).upper() for part in path.strip('/').split('/')))

def independently_read(path):
    image = pycdlib.PyCdlib()
    image.open(str(path))
    views = {}
    try:
        for label, argument in (('primary', 'iso_path'), ('joliet', 'joliet_path')):
            if label == 'joliet' and (not image.has_joliet()):
                continue
            files = {}
            for directory, _, names in image.walk(**{argument: '/'}):
                for name in names:
                    actual = directory.rstrip('/') + '/' + name

                    class DigestSink:

                        def __init__(self):
                            self.digest = hashlib.sha256()
                            self.size = 0

                        def write(self, block):
                            self.digest.update(block)
                            self.size += len(block)
                            return len(block)
                    sink = DigestSink()
                    image.get_file_from_iso_fp(sink, blocksize=8 << 20, **{argument: actual})
                    key = independent_key(actual)
                    assert key not in files
                    files[key] = {'size': sink.size, 'sha256': sink.digest.hexdigest()}
            views[label] = files
    finally:
        image.close()
    return views

def assert_inventory(path, rows):
    expected = {r['path']: {'size': r['size'], 'sha256': r['sha256']} for r in rows}
    views = independently_read(path)
    assert views and all((files == expected for files in views.values())), str(path)
    return list(views)

def independent_outside_check(source, target, baseline):
    """Derive owned source fields using pycdlib and raw parent directories."""
    image = pycdlib.PyCdlib()
    image.open(str(source))
    changed = {r['path']: r for r in baseline['changed_files']}
    ranges = []
    try:
        with source.open('rb') as stream:
            for label, argument in (('primary', 'iso_path'), ('joliet', 'joliet_path')):
                if label == 'joliet' and (not image.has_joliet()):
                    continue
                for directory, _, names in image.walk(**{argument: '/'}):
                    for name in names:
                        actual = directory.rstrip('/') + '/' + name
                        key = independent_key(actual)
                        if key not in changed:
                            continue
                        row = changed[key]
                        if row['source_size'] == row['target_size']:
                            ranges.extend(((at, at + size) for at, size in image.get_file_byte_extents(**{argument: actual})))
                        else:
                            record = image.get_record(**{argument: actual})
                            parent = record.parent
                            at = parent.extent_location() * SECTOR
                            stream.seek(at)
                            data = stream.read(parent.data_length)
                            position, found = (0, 0)
                            while position < len(data):
                                size = data[position]
                                if not size:
                                    position = (position // SECTOR + 1) * SECTOR
                                    continue
                                raw = data[position:position + size]
                                if raw[33:33 + raw[32]] == record.file_ident:
                                    ranges.extend(((at + position + 1, at + position + 18), (at + position + 26, at + position + 28)))
                                    found += 1
                                position += size
                            assert found > 0
            if any((r['source_size'] != r['target_size'] for r in changed.values())):
                for sector in range(16, 272):
                    stream.seek(sector * SECTOR)
                    block = stream.read(SECTOR)
                    if block[0] in (1, 2):
                        ranges.append((sector * SECTOR + 80, sector * SECTOR + 88))
                    if block[0] == 255:
                        break
    finally:
        image.close()
    merged = []
    for a, b in sorted(set(ranges)):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    cursor, outside = (0, 0)
    with source.open('rb') as a, target.open('rb') as b:
        while (block := a.read(8 << 20)):
            other = b.read(len(block))
            assert len(other) == len(block)
            left = 0
            for start, end in merged:
                lo, hi = (max(cursor, start), min(cursor + len(block), end))
                if lo < hi:
                    assert block[left:lo - cursor] == other[left:lo - cursor], f'Unowned source bytes at {cursor + left:x}'
                    outside += lo - cursor - left
                    left = hi - cursor
            assert block[left:] == other[left:], f'Unowned source bytes at {cursor + left:x}'
            outside += len(block) - left
            cursor += len(block)
    return {'status': 'PASS', 'independently_derived_owned_ranges': [{'offset': a, 'size': b - a} for a, b in merged], 'source_bytes_outside_owned_resources_and_metadata_unchanged': outside}

def make_iso(path, files):
    image = pycdlib.PyCdlib()
    image.new(interchange_level=4, joliet=3, vol_ident='COMPAT_TEST_ONLY')
    directories = sorted({str(parent) for name in files for parent in PurePosixPath(name).parents if str(parent) != '/'}, key=lambda s: (s.count('/'), s))
    for name in directories:
        image.add_directory(iso_path=name, joliet_path=name)
    handles = []
    for name, value in sorted(files.items(), reverse=True):
        handle = io.BytesIO(value)
        handles.append(handle)
        image.add_fp(handle, len(value), iso_path=name + ';1', joliet_path=name)
    try:
        image.write(str(path))
    finally:
        image.close()

def remake_iso(source, target):
    image, original = (pycdlib.PyCdlib(), pycdlib.PyCdlib())
    original.open(str(source))
    image.new(interchange_level=4, joliet=3, vol_ident='SAME_GAME_FILES')
    with ISOImage(source) as parsed:
        rows = list(parsed.files.values())
    directories = sorted({str(parent) for row in rows for parent in PurePosixPath(row['path']).parents if str(parent) != '/'}, key=lambda s: (s.count('/'), s))
    for name in directories:
        image.add_directory(iso_path=name, joliet_path=name)
    handles = ExitStack()
    try:
        for row in sorted(rows, key=lambda r: r['path'], reverse=True):
            handle = handles.enter_context(original.open_file_from_iso(iso_path=row['actual_path']))
            image.add_fp(handle, row['size'], iso_path=row['path'] + ';1', joliet_path=row['path'])
        image.write(str(target))
    finally:
        image.close()
        handles.close()
        original.close()

def update_volume(stream, descriptors):
    stream.seek(0, 2)
    end = stream.tell()
    stream.write(bytes(-end % SECTOR))
    blocks = (end + SECTOR - 1) // SECTOR
    for offset in descriptors:
        stream.seek(offset + 80)
        stream.write(struct.pack('<I', blocks) + struct.pack('>I', blocks))

def separate_joliet_copy(path, member):
    with ISOImage(path) as image:
        entries = image.aliases[member]
        primary_at = image.files[member]['records'][0]['record_at']
        chosen = next((e for e in entries if e['records'][0]['record_at'] != primary_at))
        assert len(chosen['records']) == 1
        value = image.read_entry(chosen, 0, chosen['size'])
        record_at = chosen['records'][0]['record_at']
        descriptors = image.descriptors[:]
    with path.open('r+b') as stream:
        stream.seek(0, 2)
        stream.write(bytes(-stream.tell() % SECTOR))
        at = stream.tell()
        stream.write(value)
        stream.seek(record_at + 2)
        stream.write(struct.pack('<I', at // SECTOR) + struct.pack('>I', at // SECTOR))
        update_volume(stream, descriptors)

def split_extent(path, member, cut):
    with ISOImage(path) as image:
        entries = image.aliases[member]
        assert all((len(e['records']) == 1 and len(e['spans']) == 1 for e in entries))
        assert all((e['spans'] == entries[0]['spans'] for e in entries))
        size = entries[0]['size']
        old = entries[0]['spans'][0]['physical']
        record_positions = sorted({e['records'][0]['record_at'] for e in entries})
        descriptors = image.descriptors[:]
    assert 0 < cut < size and cut % SECTOR == 0
    with path.open('rb') as source, path.open('r+b') as stream:
        stream.seek(0, 2)
        stream.write(bytes(-stream.tell() % SECTOR))
        tail_at = stream.tell()
        source.seek(old + cut)
        remaining = size - cut
        while remaining:
            value = source.read(min(remaining, 8 << 20))
            assert value
            stream.write(value)
            remaining -= len(value)
        for at in record_positions:
            sector = at // SECTOR * SECTOR
            offset = at - sector
            stream.seek(sector)
            directory = bytearray(stream.read(SECTOR))
            length = directory[offset]
            assert directory[-length:] == bytes(length), 'Fixture directory needs another sector'
            first = bytearray(directory[offset:offset + length])
            second = bytearray(first)
            first[25] |= 128
            first[10:18] = struct.pack('<I', cut) + struct.pack('>I', cut)
            second[25] &= 127
            second[2:10] = struct.pack('<I', tail_at // SECTOR) + struct.pack('>I', tail_at // SECTOR)
            second[10:18] = struct.pack('<I', size - cut) + struct.pack('>I', size - cut)
            directory = directory[:offset] + first + second + directory[offset + length:-length]
            assert len(directory) == SECTOR
            stream.seek(sector)
            stream.write(directory)
        update_volume(stream, descriptors)

def call_app(project, args, result):
    command = [str(project / 'dist' / (project.name + '.exe'))] if (project / 'dist' / (project.name + '.exe')).exists() else [sys.executable, str(project / 'patcher.py')]
    value = subprocess.run(command + list(map(str, args)) + ['--result-json', str(result)], capture_output=True, text=True, encoding='utf-8', timeout=900)
    actual = json.loads(result.read_text('utf-8'))
    return (value.returncode, actual)

def run_synthetic():
    root = WORK / 'synthetic_r2'
    root.mkdir()
    project = root / 'project'
    project.mkdir()
    before = {'/UMD_DATA.BIN': b'RESOURCE_FREE_TEST', '/PSP_GAME/EQUAL.BIN': bytes(range(256)) * 32, '/PSP_GAME/GROW.BIN': bytes(range(256)) * 40}
    after = dict(before)
    after['/PSP_GAME/EQUAL.BIN'] = before['/PSP_GAME/EQUAL.BIN'][:3000] + b'A' * 3200 + before['/PSP_GAME/EQUAL.BIN'][6200:]
    after['/PSP_GAME/GROW.BIN'] = before['/PSP_GAME/GROW.BIN'] + b'GROWTH' * 1000
    source = root / 'source.iso'
    make_iso(source, before)
    rows, expected, segments = ([], [], [])
    with zipfile.ZipFile(project / 'payload.zip', 'x', compression=zipfile.ZIP_STORED) as payload:
        for name in sorted(before):
            a, b = (before[name], after[name])
            row = {'path': name, 'source_size': len(a), 'target_size': len(b), 'source_sha256': hashlib.sha256(a).hexdigest(), 'target_sha256': hashlib.sha256(b).hexdigest()}
            expected.append({'path': name, 'size': len(b), 'sha256': row['target_sha256']})
            if a != b:
                common = 2048
                blob = b[common:]
                compressed = zlib.compress(blob)
                entry = {'kind': 'data', 'payload': f'data/{len(segments)}.zlib', 'size': len(blob), 'sha256': hashlib.sha256(blob).hexdigest(), 'compressed_sha256': hashlib.sha256(compressed).hexdigest()}
                payload.writestr(entry['payload'], compressed)
                row['operations'] = [{'kind': 'copy', 'offset': 0, 'size': common}, entry]
                segments.append(entry)
            rows.append(row)
        manifest = {'format': FORMAT, 'disc_id': 'SYNTHETIC', 'files': rows, 'segments': segments}
        payload.writestr('manifest.json', json.dumps(manifest).encode())
    save(project / 'patcher_config.json', {'title': '纯合成兼容验证', 'disc_id': 'SYNTHETIC', 'payload_sha256': sha(project / 'payload.zip')})
    reference = WORK / 'chronostasia/project/patcher.py'
    shutil.copyfile(reference, project / 'patcher.py')
    for name in ('patch_engine.py', 'iso_files.py'):
        shutil.copyfile(WORK / name, project / name)
    successes, failures = ([], [])
    alternate = root / 'multiextent_alias.iso'
    shutil.copyfile(source, alternate)
    separate_joliet_copy(alternate, '/PSP_GAME/EQUAL.BIN')
    split_extent(alternate, '/PSP_GAME/GROW.BIN', 4096)
    for label, value in (('primary_joliet', source), ('growth_multiextent_and_distinct_equal_alias', alternate)):
        output = root / f'{label}_patched.iso'
        code, result = call_app(project, ['--apply', value, output], root / f'{label}.json')
        assert code == 0 and result['status'] == 'PASS', result
        assert_inventory(output, expected)
        assert result['original_tail_preserved']
        successes.append({'case': label, 'result': result})

    def reject(label, arguments):
        code, result = call_app(project, arguments, root / f'refusal_{label}.json')
        assert code != 0 and result['status'] == 'FAIL', label
        failures.append({'case': label, 'error': result['error']})
    reject('same_path', ['--apply', source, source])
    reject('existing_output', ['--apply', source, root / 'primary_joliet_patched.iso'])
    existing_partial = root / 'existing.iso.partial'
    existing_partial.write_bytes(b'PRESERVE_PARTIAL')
    reject('existing_partial', ['--apply', source, root / 'existing.iso'])
    assert existing_partial.read_bytes() == b'PRESERVE_PARTIAL'
    wrong = root / 'same_size_wrong.iso'
    shutil.copyfile(source, wrong)
    with ISOImage(wrong) as image:
        at = image.files['/UMD_DATA.BIN']['spans'][0]['physical']
    with wrong.open('r+b') as stream:
        stream.seek(at)
        stream.write(b'X')
    reject('same_size_corruption', ['--apply', wrong, root / 'wrong_refused.iso'])
    for label, content in (('missing', {k: v for k, v in before.items() if 'GROW' not in k}), ('extra', {**before, '/EXTRA.BIN': b'X'})):
        path = root / f'{label}.iso'
        make_iso(path, content)
        reject(label, ['--apply', path, root / f'{label}_refused.iso'])
    mismatch = root / 'alias_wrong.iso'
    shutil.copyfile(source, mismatch)
    separate_joliet_copy(mismatch, '/PSP_GAME/EQUAL.BIN')
    with ISOImage(mismatch) as image:
        primary_at = image.files['/PSP_GAME/EQUAL.BIN']['spans'][0]['physical']
        at = next((e['spans'][0]['physical'] for e in image.aliases['/PSP_GAME/EQUAL.BIN'] if e['spans'][0]['physical'] != primary_at))
    with mismatch.open('r+b') as stream:
        stream.seek(at)
        stream.write(b'X')
    reject('joliet_copy_corruption', ['--apply', mismatch, root / 'alias_refused.iso'])
    for label in ('bad_endian', 'overlap', 'truncated'):
        path = root / f'{label}.iso'
        shutil.copyfile(source, path)
        with ISOImage(path) as image:
            entry = image.files['/PSP_GAME/GROW.BIN']
            at = entry['records'][0]['record_at']
            other = image.files['/PSP_GAME/EQUAL.BIN']['records'][0]['lba']
            truncate_at = entry['spans'][0]['physical'] + 1
        with path.open('r+b') as stream:
            if label == 'bad_endian':
                stream.seek(at + 6)
                stream.write(b'\xff\xff\xff\xff')
            elif label == 'overlap':
                stream.seek(at + 2)
                stream.write(struct.pack('<I', other) + struct.pack('>I', other))
            else:
                stream.truncate(truncate_at)
        reject(label, ['--apply', path, root / f'{label}_refused.iso'])
    with (project / 'payload.zip').open('ab') as stream:
        stream.write(b'IDENTITY_DRIFT')
    reject('embedded_payload_corruption', ['--self-check'])
    assert all((not p.exists() for p in root.glob('*_refused.iso')))
    result = {'status': 'PASS', 'resource_free': True, 'successes': successes, 'refusals': failures, 'runtime_tested': False}
    save(REPORT / '通用扩展合成验证.json', result)
    stage(f'文件内差分/增长扩展合成验证通过：{len(successes)}类多视图/分段布局、{len(failures)}类拒绝条件；未启动游戏。')
    print(json.dumps({'status': 'PASS', 'successes': len(successes), 'refusals': len(failures)}, ensure_ascii=False))

def build_fixtures(key, resume=False):
    baseline = json.loads((REPORT / f'{key}_基线与载荷.json').read_text('utf-8'))
    root = WORK / key / 'tests_r2'
    if resume:
        assert key == 'miyako' and root.is_dir()
    else:
        root.mkdir()
    source = Path(baseline['source'])
    metadata = root / 'metadata_tail.iso'
    if not resume:
        shutil.copyfile(source, metadata)
        with metadata.open('r+b') as stream:
            stream.seek(16 * SECTOR + 813)
            stream.write(b'2026120712000000\x00')
            stream.seek(0, 2)
            stream.write(b'UNCHANGED_GAME_FILES_DIFFERENT_TAIL' * 200)
    stage(f'{key}正在生成同内容重排镜像；原盘和所有旧成品仍只读保留。')
    reordered = root / 'reordered.iso'
    if not resume:
        remake_iso(source, reordered)
    multi = root / 'multiextent_alias.iso'
    if not resume:
        shutil.copyfile(reordered, multi)
        separate_joliet_copy(multi, '/PSP_GAME/SYSDIR/EBOOT.BIN')
    else:
        for existing in (metadata, reordered, multi):
            assert_inventory(existing, baseline['original_files'])
    member = '/PSP_GAME/USRDIR/RES.DAT' if key == 'chronostasia' else '/PSP_GAME/INSDIR/INSTALL.BIN'
    member_size = next((r['size'] for r in baseline['original_files'] if r['path'] == member))
    cut = 1048576 if key == 'chronostasia' else (member_size - (8 << 20)) // SECTOR * SECTOR
    split_extent(multi, member, cut)
    layouts = [{'label': 'original', 'path': str(source)}, {'label': 'metadata_tail', 'path': str(metadata)}, {'label': 'reordered', 'path': str(reordered)}, {'label': 'multiextent_alias', 'path': str(multi)}]
    with ISOImage(source) as a, ISOImage(reordered) as b:
        assert any((a.files[p]['spans'] != b.files[p]['spans'] for p in a.files))
    for row in layouts:
        stage(f"{key}正在独立核对{row['label']}测试输入的全部游戏文件。")
        row['views'] = assert_inventory(Path(row['path']), baseline['original_files'])
        row['sha256'] = sha(row['path'])
        row['size'] = Path(row['path']).stat().st_size
    save(REPORT / f'{key}_测试输入.json', layouts)
    stage(f'{key}四种输入布局全部通过独立内部文件校验；重排、多段与独立Joliet副本均已构造。')
    print(json.dumps({'game': key, 'layouts': layouts}, ensure_ascii=False, indent=2))

def test_actual(key, exe):
    baseline = json.loads((REPORT / f'{key}_基线与载荷.json').read_text('utf-8'))
    layouts = json.loads((REPORT / f'{key}_测试输入.json').read_text('utf-8'))
    results = []
    for layout in layouts:
        label = layout['label']
        source = Path(layout['path'])
        output = WORK / key / 'tests_r2' / f'{label}_patched.iso'
        result_path = REPORT / f'{key}_EXE_{label}.json'
        stage(f'{key}正在使用最终EXE实际生成{label}布局汉化ISO，并进行独立全文件回读。')
        process = subprocess.run([str(exe), '--apply', str(source), str(output), '--result-json', str(result_path)], timeout=1200)
        result = json.loads(result_path.read_text('utf-8'))
        assert process.returncode == 0 and result['status'] == 'PASS', result
        views = assert_inventory(output, baseline['target_files'])
        outside_check = independent_outside_check(source, output, baseline)
        assert sha(source) == layout['sha256']
        assert sha(output) == result['sha256']
        if key == 'miyako':
            assert len(result['relocated_files']) == 2
            assert all((r['offset'] >= layout['size'] for r in result['relocated_files']))
        else:
            assert result['size'] == layout['size'] and (not result['metadata_write_ranges'])
        results.append({'layout': label, 'input_sha256': layout['sha256'], 'output_sha256': result['sha256'], 'output_size': result['size'], 'views_independently_verified': views, 'all_accepted_native_file_hashes_match': True, 'source_unchanged': True, 'independent_outside_check': outside_check, 'outside_write_ranges_unchanged_bytes': result['outside_write_ranges_unchanged_bytes']})
        save(REPORT / f'{key}_最终EXE多布局验证.json', {'status': 'IN_PROGRESS', 'layouts': results, 'runtime_tested': False})
        stage(f"{key}最终EXE的{label}布局生成与独立回读通过；{len(baseline['target_files'])}个目标资源SHA与旧补丁相同。")
    final = {'status': 'PASS', 'exe': str(exe), 'exe_sha256': sha(exe), 'layouts': results, 'game_translation_font_layout_changed': False, 'runtime_tested': False}
    save(REPORT / f'{key}_最终EXE多布局验证.json', final)
    print(json.dumps(final, ensure_ascii=False, indent=2))

def test_actual_refusals(key, exe):
    baseline = json.loads((REPORT / f'{key}_基线与载荷.json').read_text('utf-8'))
    root = WORK / key / 'refusals'
    root.mkdir()
    source = Path(baseline['source'])
    wrong = root / 'same_size_wrong_content.iso'
    shutil.copyfile(source, wrong)
    with ISOImage(wrong) as image:
        at = image.files['/PSP_GAME/ICON0.PNG']['spans'][0]['physical']
    with wrong.open('r+b') as stream:
        stream.seek(at)
        original_byte = stream.read(1)
        stream.seek(at)
        stream.write(bytes([original_byte[0] ^ 1]))
    partial = root / 'partial_output.iso.partial'
    partial.write_bytes(b'KEEP_EXISTING_PARTIAL')
    existing = root / 'existing_output.iso'
    existing.write_bytes(b'KEEP_EXISTING_OUTPUT')
    cases = [('same_path', ['--apply', source, source]), ('existing_output', ['--apply', source, existing]), ('existing_partial', ['--apply', source, root / 'partial_output.iso']), ('same_size_internal_corruption', ['--apply', wrong, root / 'wrong_refused.iso'])]
    failures = []
    for label, arguments in cases:
        result_path = REPORT / f'{key}_EXE拒绝_{label}.json'
        process = subprocess.run([str(exe)] + list(map(str, arguments)) + ['--result-json', str(result_path)], timeout=300)
        result = json.loads(result_path.read_text('utf-8'))
        assert process.returncode != 0 and result['status'] == 'FAIL'
        failures.append({'case': label, 'error': result['error']})
    assert existing.read_bytes() == b'KEEP_EXISTING_OUTPUT' and partial.read_bytes() == b'KEEP_EXISTING_PARTIAL'
    assert not (root / 'wrong_refused.iso').exists() and (not (root / 'wrong_refused.iso.partial').exists())
    assert sha(source) == baseline['source_iso_sha256_audit_only']
    result = {'status': 'PASS', 'game': key, 'actual_final_exe': str(exe), 'refusals': failures, 'all_failures_before_output_creation': True, 'source_and_existing_outputs_preserved': True, 'runtime_tested': False}
    save(REPORT / f'{key}_最终EXE反例验证.json', result)
    stage(f'{key}最终EXE四类反例全部正确拒绝，原盘、既有输出和未完成文件未被改写。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('synthetic', 'fixtures', 'actual', 'refusals'))
    parser.add_argument('key', nargs='?')
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--resume-fixture', action='store_true')
    args = parser.parse_args()
    if args.phase == 'synthetic':
        run_synthetic()
    elif args.phase == 'fixtures':
        build_fixtures(args.key, args.resume_fixture)
    elif args.phase == 'actual':
        test_actual(args.key, args.exe)
    else:
        test_actual_refusals(args.key, args.exe)
