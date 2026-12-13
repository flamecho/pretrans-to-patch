"""Run the actual game patch EXE on equivalent layouts and independent readers."""
import _ptp_source_config_664804aeb3 as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import pycdlib
WORK = Path(__file__).resolve().parent
PROJECT = WORK / 'patcher_v0_1_1'
sys.path.insert(0, str(PROJECT))
from iso_files import ISOImage
from iso_validation_helpers import assert_inventory, independent_outside_check, remake_iso, separate_joliet_copy, split_extent, update_volume
from task_support import save, stage
SOURCE = Path(_ptp_config.value('input_ec7b6932a6'))
EXE = PROJECT / 'dist/Alice_Toybox_PSP_简体中文补丁_20261208.exe'
ROOT = WORK / 'iso_compatibility_v0_1_1'
FIXTURES = WORK / 'iso_compatibility_v1'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def call(label, arguments):
    path = ROOT / f'{label}.json'
    process = subprocess.run([str(EXE), *map(str, arguments), '--result-json', str(path)], timeout=600)
    return (process.returncode, json.loads(path.read_text(encoding='utf-8')))

def split_directory_aware(path, member, cut):
    """Repack each complete parent directory; records never cross sectors."""
    image = pycdlib.PyCdlib()
    image.open(str(path))
    parents = {}
    try:
        for argument in ['iso_path', 'joliet_path']:
            record = image.get_record(**{argument: member + (';1' if argument == 'iso_path' else '')})
            parent = record.parent
            parents[parent.extent_location() * 2048, parent.data_length] = record.file_ident
    finally:
        image.close()
    with ISOImage(path) as parsed:
        entries = parsed.aliases[member]
        assert all((len(e['spans']) == 1 and e['spans'] == entries[0]['spans'] for e in entries))
        old, size = (entries[0]['spans'][0]['physical'], entries[0]['size'])
        descriptors = parsed.descriptors[:]
    assert 0 < cut < size and cut % 2048 == 0
    with path.open('rb') as source, path.open('r+b') as stream:
        stream.seek(0, 2)
        stream.write(bytes(-stream.tell() % 2048))
        tail = stream.tell()
        source.seek(old + cut)
        remaining = size - cut
        while remaining:
            chunk = source.read(min(remaining, 8 << 20))
            assert chunk
            stream.write(chunk)
            remaining -= len(chunk)
        for (at, capacity), identity in parents.items():
            stream.seek(at)
            data = stream.read(capacity)
            rows, pos, found = ([], 0, 0)
            while pos < capacity:
                length = data[pos]
                if not length:
                    pos = (pos // 2048 + 1) * 2048
                    continue
                row = bytearray(data[pos:pos + length])
                assert len(row) == length and pos % 2048 + length <= 2048
                if row[33:33 + row[32]] == identity:
                    first, second = (bytearray(row), bytearray(row))
                    first[25] |= 128
                    first[10:18] = struct.pack('<I', cut) + struct.pack('>I', cut)
                    second[2:10] = struct.pack('<I', tail // 2048) + struct.pack('>I', tail // 2048)
                    second[10:18] = struct.pack('<I', size - cut) + struct.pack('>I', size - cut)
                    rows.extend([first, second])
                    found += 1
                else:
                    rows.append(row)
                pos += length
            assert found == 1
            rebuilt = bytearray()
            for row in rows:
                if len(rebuilt) % 2048 + len(row) > 2048:
                    rebuilt.extend(bytes(-len(rebuilt) % 2048))
                rebuilt.extend(row)
            assert len(rebuilt) <= capacity
            stream.seek(at)
            stream.write(rebuilt.ljust(capacity, b'\x00'))
        update_volume(stream, descriptors)

def main():
    ROOT.mkdir(exist_ok=True)
    manifest = json.loads((PROJECT / 'manifest.json').read_text(encoding='utf-8'))
    original = [{'path': r['path'], 'size': r['source_size'], 'sha256': r['source_sha256']} for r in manifest['files']]
    target = [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]
    baseline = {'changed_files': [r for r in manifest['files'] if 'operations' in r]}
    source_sha = sha(SOURCE)
    metadata = FIXTURES / 'metadata_tail.iso'
    if not metadata.exists():
        shutil.copyfile(SOURCE, metadata)
    with metadata.open('r+b') as stream:
        stream.seek(16 * 2048 + 813)
        stream.write(b'2026120800000000\x00')
        if stream.seek(0, 2) == SOURCE.stat().st_size:
            stream.write(b'ALICE_COMPATIBILITY_PADDING_20261208' * 400)
    reordered = FIXTURES / 'reordered.iso'
    stage('固定模板EXE已构建并通过实际窗口检查；正在生成与原盘文件完全相同的重排ISO测试输入。')
    if not reordered.exists():
        remake_iso(SOURCE, reordered)
    assert_inventory(reordered, original)
    multi = FIXTURES / 'multiextent_alias_v2.iso'
    size = next((r['size'] for r in original if r['path'] == '/PSP_GAME/USRDIR/DATA.CPK'))
    cut = (size - (2 << 20)) // 2048 * 2048
    copy = next((o for r in baseline['changed_files'] if r['path'].endswith('/DATA.CPK') for o in r['operations'] if o['kind'] == 'copy'))
    assert copy['offset'] < cut < copy['offset'] + copy['size']
    if not multi.exists():
        shutil.copyfile(reordered, multi)
        separate_joliet_copy(multi, '/PSP_GAME/SYSDIR/EBOOT.BIN')
        split_directory_aware(multi, '/PSP_GAME/USRDIR/DATA.CPK', cut)
    equal = FIXTURES / 'equal_multiextent.iso'
    if not equal.exists():
        shutil.copyfile(reordered, equal)
        split_extent(equal, '/PSP_GAME/SYSDIR/EBOOT.BIN', 65536)
    layouts = [('original', SOURCE), ('metadata_tail', metadata), ('reordered', reordered), ('growth_multiextent_distinct_eboot_alias', multi), ('equal_multiextent', equal)]
    with ISOImage(SOURCE) as a, ISOImage(reordered) as b:
        assert any((a.files[p]['spans'] != b.files[p]['spans'] for p in a.files))
    successes = []
    for name, source in layouts:
        stage(f'正在用最终EXE生成{name}布局汉化ISO，并独立核对全部45个文件和写入范围。')
        assert_inventory(source, original)
        before_sha = sha(source)
        output = ROOT / f'{name}_patched.iso'
        code, result = call(f'apply_{name}', ['--apply', source, output])
        assert code == 0 and result['status'] == 'PASS', result
        views = assert_inventory(output, target)
        raw = independent_outside_check(source, output, baseline)
        assert sha(source) == before_sha
        assert sha(output) == result['sha256']
        successes.append({'layout': name, 'source': str(source), 'output': str(output), 'input_sha256': before_sha, 'output_sha256': result['sha256'], 'output_size': output.stat().st_size, 'independent_views': views, 'independent_outside_check': raw, 'source_unchanged': True})
        save(WORK / 'text_audit/actual_exe_compatibility.json', {'status': 'IN_PROGRESS', 'layouts': successes, 'runtime_tested': False})
        stage(f'{name}布局通过：全部目标文件SHA256匹配，原有非修改范围逐字节保持一致。')
    wrong = ROOT / 'same_size_corruption.iso'
    shutil.copyfile(reordered, wrong)
    with ISOImage(wrong) as image:
        at = image.files['/PSP_GAME/PARAM.SFO']['spans'][0]['physical']
    with wrong.open('r+b') as stream:
        stream.seek(at)
        old = stream.read(1)
        stream.seek(at)
        stream.write(bytes([old[0] ^ 1]))
    existing, partial = (ROOT / 'keep_existing.iso', ROOT / 'keep_partial.iso.partial')
    existing.write_bytes(b'PRESERVE_EXISTING_OUTPUT')
    partial.write_bytes(b'PRESERVE_PARTIAL_OUTPUT')
    tests = [('same_path', ['--apply', SOURCE, SOURCE]), ('existing_output', ['--apply', SOURCE, existing]), ('existing_partial', ['--apply', SOURCE, ROOT / 'keep_partial.iso']), ('same_size_internal_corruption', ['--apply', wrong, ROOT / 'refused.iso'])]
    failures = []
    for label, args in tests:
        code, result = call('refusal_' + label, args)
        assert code != 0 and result['status'] == 'FAIL', result
        failures.append({'case': label, 'error': result['error']})
    assert existing.read_bytes() == b'PRESERVE_EXISTING_OUTPUT' and partial.read_bytes() == b'PRESERVE_PARTIAL_OUTPUT'
    assert not (ROOT / 'refused.iso').exists() and (not (ROOT / 'refused.iso.partial').exists())
    assert sha(SOURCE) == source_sha
    malformed = ROOT / 'malformed_directory.iso'
    shutil.copyfile(SOURCE, malformed)
    with ISOImage(malformed) as parsed:
        row = parsed.files['/PSP_GAME/USRDIR/DATA.CPK']['records'][0]
        other = parsed.files['/PSP_GAME/SYSDIR/EBOOT.BIN']['records'][0]['lba']
    at = row['record_at']
    with malformed.open('rb') as stream:
        stream.seek(at)
        original_record = stream.read(256)
    variants = [('missing_and_extra_path', lambda b: b.__setitem__(33, ord('X'))), ('bad_endian_pair', lambda b: b.__setitem__(slice(6, 10), b'\xff' * 4)), ('overlapping_file_extent', lambda b: b.__setitem__(slice(2, 10), struct.pack('<I', other) + struct.pack('>I', other)))]
    for label, mutate in variants:
        block = bytearray(original_record)
        mutate(block)
        with malformed.open('r+b') as stream:
            stream.seek(at)
            stream.write(block)
        code, result = call('refusal_' + label, ['--apply', malformed, ROOT / f'{label}_refused.iso'])
        assert code != 0 and result['status'] == 'FAIL', result
        assert not (ROOT / f'{label}_refused.iso').exists()
        failures.append({'case': label, 'error': result['error']})
    with malformed.open('r+b') as stream:
        stream.seek(at)
        stream.write(original_record)
        stream.truncate(row['lba'] * 2048 + 1)
    code, result = call('refusal_truncated', ['--apply', malformed, ROOT / 'truncated_refused.iso'])
    assert code != 0 and result['status'] == 'FAIL', result
    failures.append({'case': 'truncated_iso', 'error': result['error']})
    report = {'status': 'PASS', 'exe_sha256': sha(EXE), 'layouts': successes, 'refusals': failures, 'original_input_sha256': source_sha, 'runtime_tested': False, 'game_or_emulator_launched': False}
    save(WORK / 'text_audit/actual_exe_compatibility.json', report)
    stage('最终补丁EXE的5种实际ISO布局及8种拒绝条件全部通过；未启动游戏或模拟器。')
    print(json.dumps({'layouts': len(successes), 'refusals': len(failures), 'status': 'PASS'}), flush=True)
if __name__ == '__main__':
    main()
