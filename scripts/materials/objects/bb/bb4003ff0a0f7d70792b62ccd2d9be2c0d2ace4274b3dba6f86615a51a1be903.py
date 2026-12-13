"""Apply this title's final EXE to independently checked ISO layouts."""
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
from hyakki_intake import WORK, REPORT, ORIGINAL_ISO, save_json, progress
import sys
sys.path.insert(0, str(WORK / 'patcher_v0_1_3_growth'))
from hyakki_iso_validation_helpers import ISOImage, assert_inventory, independent_outside_check, remake_iso, separate_joliet_copy, split_directory_aware, split_extent
PROJECT = WORK / 'patcher_v0_1_3_growth'
EXE = PROJECT / 'dist/百鬼夜行_简体中文补丁_v0.1.3.exe'
ROOT = WORK / 'iso_validation_v0_1_3'
EVIDENCE = REPORT / '补丁器验证_v0.1.3'

def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def call(label, arguments):
    report = EVIDENCE / f'{label}.json'
    process = subprocess.run([str(EXE), *map(str, arguments), '--result-json', str(report)], capture_output=True, timeout=900)
    assert report.exists(), (label, process.returncode, process.stderr)
    return (process.returncode, json.loads(report.read_text('utf-8')))

def main():
    assert (PROJECT / 'iso_files.py').read_bytes() == (WORK / 'patcher_v0_1_2_growth/iso_files.py').read_bytes()
    ROOT.mkdir()
    EVIDENCE.mkdir()
    manifest = json.loads((PROJECT / 'manifest.json').read_text('utf-8'))
    original = [{'path': r['path'], 'size': r['source_size'], 'sha256': r['source_sha256']} for r in manifest['files']]
    target = [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]
    baseline = {'changed_files': [r for r in manifest['files'] if 'operations' in r]}
    source_sha = file_sha(ORIGINAL_ISO)
    code, embedded = call('embedded_self_check', ['--self-check'])
    assert code == 0 and embedded['status'] == 'PASS_EMBEDDED_PAYLOAD'
    gui_report = EVIDENCE / 'actual_window.json'
    subprocess.run([str(EXE), '--gui-self-test', str(gui_report)], check=True, timeout=90)
    gui = json.loads(gui_report.read_text('utf-8'))
    assert gui['mapped'] and gui['all_widgets_fit'] and gui['payload_checked']
    assert gui['buttons'] == ['浏览…', '生成汉化 ISO']
    metadata = ROOT / 'metadata_tail.iso'
    shutil.copyfile(ORIGINAL_ISO, metadata)
    with metadata.open('r+b') as stream:
        stream.seek(16 * 2048 + 813)
        stream.write(b'2026120909000000\x00')
        stream.seek(0, 2)
        stream.write(b'HYAKKI_IDENTICAL_FILES_DIFFERENT_TAIL' * 400)
    reordered = ROOT / 'reordered.iso'
    progress('补丁器实际窗口及嵌入载荷自检通过；构造同内部文件的重排ISO与分段/副本测试输入。')
    remake_iso(ORIGINAL_ISO, reordered)
    assert_inventory(reordered, original)
    with ISOImage(ORIGINAL_ISO) as a, ISOImage(reordered) as b:
        assert any((a.files[p]['spans'] != b.files[p]['spans'] for p in a.files))
    growing = '/PSP_GAME/USRDIR/DATA/DATA0.CPK'
    row = next((r for r in baseline['changed_files'] if r['path'] == growing))
    copies = [op for op in row['operations'] if op['kind'] == 'copy' and op['size'] > 65536]
    chosen = max(copies, key=lambda r: r['size'])
    cut = (chosen['offset'] + chosen['size'] // 2) // 2048 * 2048
    assert chosen['offset'] < cut < chosen['offset'] + chosen['size']
    multi = ROOT / 'growth_multiextent_alias.iso'
    shutil.copyfile(reordered, multi)
    separate_joliet_copy(multi, '/PSP_GAME/SYSDIR/EBOOT.BIN')
    split_directory_aware(multi, growing, cut)
    equal = ROOT / 'equal_multiextent.iso'
    shutil.copyfile(reordered, equal)
    split_directory_aware(equal, '/PSP_GAME/SYSDIR/EBOOT.BIN', 65536)
    layouts = [('original', ORIGINAL_ISO), ('metadata_tail', metadata), ('reordered', reordered), ('growth_multiextent_distinct_eboot_alias', multi), ('equal_multiextent', equal)]
    successes = []
    for label, source in layouts:
        progress(f'最终补丁EXE正在生成{label}布局；将独立读取全部49个文件并比较原有非修改范围。')
        assert_inventory(source, original)
        before_sha = file_sha(source)
        output = ROOT / f'{label}_patched.iso'
        code, result = call(f'apply_{label}', ['--apply', source, output])
        assert code == 0 and result['status'] == 'PASS', result
        views = assert_inventory(output, target)
        outside = independent_outside_check(source, output, baseline)
        assert file_sha(source) == before_sha
        assert file_sha(output) == result['sha256']
        assert len(result['relocated_files']) == 2
        assert all((r['offset'] >= source.stat().st_size for r in result['relocated_files']))
        successes.append({'layout': label, 'input_sha256': before_sha, 'output_sha256': result['sha256'], 'output_size': result['size'], 'independent_views': views, 'all_target_files_exact': True, 'source_unchanged': True, 'independent_outside_check': outside})
        save_json(EVIDENCE / 'actual_exe_compatibility.json', {'status': 'IN_PROGRESS', 'layouts': successes, 'runtime_tested': False})
        print('PASS layout', label, flush=True)
    failures = []

    def reject(label, arguments):
        code, result = call('refusal_' + label, arguments)
        assert code != 0 and result['status'] == 'FAIL', result
        failures.append({'case': label, 'error': result['error']})
    existing = ROOT / 'existing.iso'
    partial = ROOT / 'partial.iso.partial'
    existing.write_bytes(b'KEEP_EXISTING_OUTPUT')
    partial.write_bytes(b'KEEP_PARTIAL_OUTPUT')
    reject('same_path', ['--apply', ORIGINAL_ISO, ORIGINAL_ISO])
    reject('existing_output', ['--apply', ORIGINAL_ISO, existing])
    reject('existing_partial', ['--apply', ORIGINAL_ISO, ROOT / 'partial.iso'])
    wrong = ROOT / 'same_size_corruption.iso'
    shutil.copyfile(reordered, wrong)
    with ISOImage(wrong) as image:
        at = image.files['/PSP_GAME/PARAM.SFO']['spans'][0]['physical']
    with wrong.open('r+b') as stream:
        stream.seek(at)
        value = stream.read(1)
        stream.seek(at)
        stream.write(bytes([value[0] ^ 1]))
    reject('same_size_corruption', ['--apply', wrong, ROOT / 'wrong_refused.iso'])
    malformed = ROOT / 'malformed.iso'
    shutil.copyfile(ORIGINAL_ISO, malformed)
    with ISOImage(malformed) as parsed:
        row = parsed.files[growing]['records'][0]
        at = row['record_at']
        other = parsed.files['/PSP_GAME/SYSDIR/EBOOT.BIN']['records'][0]['lba']
    with malformed.open('rb') as stream:
        stream.seek(at)
        original_record = stream.read(256)
    variants = [('missing_extra_path', lambda b: b.__setitem__(33, ord('X'))), ('bad_endian_pair', lambda b: b.__setitem__(slice(6, 10), b'\xff' * 4)), ('overlap', lambda b: b.__setitem__(slice(2, 10), struct.pack('<I', other) + struct.pack('>I', other)))]
    for label, mutate in variants:
        data = bytearray(original_record)
        mutate(data)
        with malformed.open('r+b') as stream:
            stream.seek(at)
            stream.write(data)
        output = ROOT / f'{label}_refused.iso'
        reject(label, ['--apply', malformed, output])
        assert not output.exists() and (not output.with_name(output.name + '.partial').exists())
    with malformed.open('r+b') as stream:
        stream.seek(at)
        stream.write(original_record)
        stream.truncate(row['lba'] * 2048 + 1)
    reject('truncated', ['--apply', malformed, ROOT / 'truncated_refused.iso'])
    assert existing.read_bytes() == b'KEEP_EXISTING_OUTPUT'
    assert partial.read_bytes() == b'KEEP_PARTIAL_OUTPUT'
    assert not (ROOT / 'wrong_refused.iso').exists()
    assert file_sha(ORIGINAL_ISO) == source_sha
    save_json(EVIDENCE / 'actual_exe_compatibility.json', {'status': 'PASS', 'exe_sha256': file_sha(EXE), 'source_iso_sha256': source_sha, 'layouts': successes, 'refusals': failures, 'boundary_inside_copy_operation': cut, 'runtime_tested': False, 'game_or_emulator_launched': False})
    progress('最终EXE的5种ISO布局实际生成、独立全文件/原有字节回读及8类拒绝条件通过；未启动游戏或模拟器。')
if __name__ == '__main__':
    main()
