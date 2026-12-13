"""Independently exercise the built patcher against isolated ISO layouts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
import time
import pycdlib
from intake import WORK, REPORT, SOURCE, record
from make_layout_fixtures import HashSink
EXE = WORK / 'build/patcher_dist/STARDUST_LOVERS_简体中文补丁.exe'
TEST = WORK / 'build/compatibility_test_v1'
BLOCK = 8 << 20
REFERENCE_SOURCE = '4a6bbd0cbac6d144cd5fb31d4aa756c761e4cda3e1e93e204d675aac12a42800'
REFERENCE_TARGET = '8910a896e36954ed573574bf64c0d009d7c6c63a811fd83495f6200b053850ee'

def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(BLOCK), b''):
            h.update(block)
    return h.hexdigest()

def key(path):
    return '/' + '/'.join((part.rsplit(';', 1)[0].upper() for part in path.strip('/').split('/')))

def inventory(path):
    image = pycdlib.PyCdlib()
    image.open(str(path))
    result = {}
    try:
        for directory, _, names in image.walk(iso_path='/'):
            for name in names:
                actual = directory.rstrip('/') + '/' + name
                sink = HashSink()
                image.get_file_from_iso_fp(sink, iso_path=actual)
                current = image.get_record(iso_path=actual)
                spans, logical = ([], 0)
                while current is not None:
                    assert current.file_unit_size == current.interleave_gap_size == 0
                    spans.append({'logical': logical, 'physical': (current.extent_location() + current.xattr_len) * 2048, 'size': current.data_length})
                    logical += current.data_length
                    current = current.data_continuation
                assert logical == sink.size
                result[key(actual)] = {'actual_path': actual, 'size': sink.size, 'sha256': sink.hash.hexdigest(), 'spans': spans}
    finally:
        image.close()
    return result

def relative_ranges(files, segments):
    result = []
    for seg in segments:
        start, end, covered = (seg['relative_offset'], seg['relative_offset'] + seg['size'], 0)
        for span in files[seg['file']]['spans']:
            lo, hi = (max(start, span['logical']), min(end, span['logical'] + span['size']))
            if lo < hi:
                offset = span['physical'] + lo - span['logical']
                result.append((offset, offset + hi - lo))
                covered += hi - lo
        assert covered == seg['size']
    return sorted(result)

def compare_raw(source, target, allowed):
    assert source.stat().st_size == target.stat().st_size
    a_hash, b_hash, offset, outside = (hashlib.sha256(), hashlib.sha256(), 0, 0)
    with source.open('rb') as a, target.open('rb') as b:
        while True:
            left, right = (a.read(BLOCK), b.read(BLOCK))
            assert len(left) == len(right)
            if not left:
                break
            a_hash.update(left)
            b_hash.update(right)
            cursor = 0
            for start, stop in allowed:
                lo, hi = (max(start, offset), min(stop, offset + len(left)))
                if lo < hi:
                    assert left[cursor:lo - offset] == right[cursor:lo - offset]
                    outside += lo - offset - cursor
                    cursor = hi - offset
            assert left[cursor:] == right[cursor:]
            outside += len(left) - cursor
            offset += len(left)
    return {'source_sha256': a_hash.hexdigest(), 'target_sha256': b_hash.hexdigest(), 'size': offset, 'outside_ranges_identical_bytes': outside, 'independent_write_ranges': [{'offset': a, 'size': b - a} for a, b in allowed]}

def run_cli(label, arguments, expected=0):
    report = TEST / (label + '_cli.json')
    start = time.monotonic()
    process = subprocess.run([str(EXE), *map(str, arguments), '--result-json', str(report)], capture_output=True, timeout=600)
    assert process.returncode == expected, (label, process.returncode, process.stderr)
    data = json.loads(report.read_text('utf-8'))
    assert data['status'] != 'FAIL' if expected == 0 else data['status'] == 'FAIL', (label, data)
    return {'case': label, 'exit_code': process.returncode, 'elapsed_seconds': round(time.monotonic() - start, 2), 'result': data}

def directory_entry(path, directory, filename):
    iso = pycdlib.PyCdlib()
    iso.open(str(path))
    parent = iso.get_record(iso_path=directory)
    offset, size = (parent.extent_location() * 2048, parent.data_length)
    iso.close()
    with path.open('rb') as stream:
        stream.seek(offset)
        data = stream.read(size)
    pos = 0
    while pos < len(data):
        length = data[pos]
        if not length:
            pos = (pos // 2048 + 1) * 2048
            continue
        if data[pos + 33:pos + 33 + data[pos + 32]] == filename.encode('ascii'):
            return (offset, data, pos, length)
        pos += length
    raise AssertionError(filename)

def refusal_tests():
    cases = []
    scratch = TEST / 'negative_mutable.iso'
    shutil.copyfile(SOURCE, scratch)
    assert sha_file(scratch) == REFERENCE_SOURCE

    def reject(label, source, expected_error, output=None):
        output = output or TEST / (label + '_must_not_exist.iso')
        assert not output.exists()
        result = run_cli(label, ['--apply', source, output], 1)
        assert expected_error in result['result']['error'], result
        assert not output.exists()
        result['output_not_created'] = True
        cases.append(result)
    source_files = inventory(scratch)
    icon = source_files['/PSP_GAME/ICON0.PNG']['spans'][0]['physical'] + 100

    def mutated(label, offset, before, after, error):
        assert len(before) == len(after)
        with scratch.open('r+b') as stream:
            stream.seek(offset)
            assert stream.read(len(before)) == before
            stream.seek(offset)
            stream.write(after)
        try:
            reject(label, scratch, error)
        finally:
            with scratch.open('r+b') as stream:
                stream.seek(offset)
                stream.write(before)
    with scratch.open('rb') as stream:
        stream.seek(icon)
        before = stream.read(1)
    mutated('same_size_changed_byte', icon, before, bytes([before[0] ^ 1]), '内容不匹配')
    root_off, root, pos, length = directory_entry(scratch, '/', 'UMD_DATA.BIN')
    end = (pos // 2048 + 1) * 2048
    deleted = root[:pos] + root[pos + length:end] + bytes(length) + root[end:]
    mutated('missing_file', root_off, root, deleted, '缺少')
    extra = bytearray(root[pos:pos + length])
    extra[2:10] = bytes(8)
    extra[10:18] = bytes(8)
    assert extra[32] == len(b'EXTRA_00.TXT')
    extra[33:33 + extra[32]] = b'EXTRA_00.TXT'
    last = 0
    while root[last]:
        last += root[last]
    assert last + len(extra) < 2048
    expanded = root[:last] + extra + root[last + len(extra):]
    mutated('extra_file', root_off, root, expanded, '多出')
    broken = bytearray(root)
    broken[pos + 6] ^= 1
    mutated('bad_directory_endian', root_off, root, broken, '双字节序')
    off, directory, pos, length = directory_entry(scratch, '/PSP_GAME', 'ICON0.PNG')
    overlap = bytearray(directory)
    overlap[pos + 2:pos + 10] = struct.pack('<I', root_off // 2048) + struct.pack('>I', root_off // 2048)
    mutated('overlapping_layout', off, directory, overlap, '重叠')
    truncated = TEST / 'truncated.iso'
    with SOURCE.open('rb') as stream, truncated.open('xb') as out:
        out.write(stream.read(1 << 20))
    reject('truncated_image', truncated, '镜像边界')
    same = run_cli('same_path', ['--apply', scratch, scratch], 1)
    assert '不同路径' in same['result']['error']
    cases.append(same)
    existing = TEST / 'existing_output.iso'
    existing.write_bytes(b'EXISTING OUTPUT MUST REMAIN UNCHANGED')
    existing_sha = sha_file(existing)
    result = run_cli('existing_output', ['--apply', scratch, existing], 1)
    assert '已经存在' in result['result']['error'] and sha_file(existing) == existing_sha
    result['existing_output_preserved'] = True
    cases.append(result)
    assert sha_file(scratch) == REFERENCE_SOURCE
    record('v0.1.2最终EXE拒绝测试通过：同大小文件被改一字节、缺文件、多文件、坏目录、重叠布局、截断输入、同路径和已有输出均安全拒绝；未创建错误输出，既有内容保持。')
    return {'status': 'PASS', 'cases': cases, 'isolated_source_restored_to_reference_sha256': REFERENCE_SOURCE}

def main():
    assert not TEST.exists(), 'Keep previous verification outputs'
    TEST.mkdir(parents=True)
    exe_sha = sha_file(EXE)
    manifest = json.loads((WORK / 'build/release_inputs/manifest.json').read_text('utf-8'))
    expected = {f['path']: f for f in manifest['files']}
    fixtures = json.loads((REPORT / '多布局测试输入核验.json').read_text('utf-8'))
    assert fixtures['status'] == 'PASS'
    result = {'status': 'IN_PROGRESS', 'exe_sha256': exe_sha, 'self_check': run_cli('self_check', ['--self-check']), 'cases': [], 'runtime_tested': False}
    report = REPORT / '最终EXE多布局独立核验.json'
    for fixture in fixtures['cases']:
        label, source = (fixture['label'], Path(fixture['path']))
        output = TEST / (label + '_patched.iso')
        before_sha = sha_file(source)
        applied = run_cli(label, ['--apply', source, output])
        target_files = inventory(output)
        assert set(target_files) == set(expected)
        for name, data in target_files.items():
            assert data['size'] == expected[name]['size'] and data['sha256'] == expected[name]['target_sha256'], (label, name)
        raw = compare_raw(source, output, relative_ranges(target_files, manifest['segments']))
        assert raw['source_sha256'] == before_sha
        assert raw['target_sha256'] == applied['result']['sha256']
        assert raw['independent_write_ranges'] == applied['result']['write_ranges']
        assert raw['outside_ranges_identical_bytes'] == applied['result']['outside_write_ranges_unchanged_bytes']
        if label == 'canonical':
            assert before_sha == REFERENCE_SOURCE and raw['target_sha256'] == REFERENCE_TARGET
        if label == 'multiextent':
            assert len(raw['independent_write_ranges']) > 4
        result['cases'].append({'label': label, 'source': str(source), 'output': str(output), 'application': applied, 'independent_target_files': target_files, 'raw_bytes': raw, 'source_unchanged': True})
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        record(f"v0.1.2最终EXE隔离应用通过：{label}；15个目标文件独立完整SHA一致，{len(raw['independent_write_ranges'])}个实际写入片段以外全部字节不变；源镜像SHA保持。")
        print('EXE_LAYOUT_PASS', label, raw['target_sha256'], flush=True)
    result['refusal_tests'] = refusal_tests()
    assert sha_file(EXE) == exe_sha
    result['status'] = 'PASS'
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    print('ALL_COMPATIBILITY_TESTS_PASS', flush=True)
if __name__ == '__main__':
    main()
