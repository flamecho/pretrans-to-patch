"""Run actual delta/error/cancel behavior using only newly created fake files."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import copy
import hashlib
import json
import os
import random
import struct
import threading
from pathlib import Path
import miyako_delta as codec
from build_gui_exe import probe_runtime

def bytes_sha(data):
    return hashlib.sha256(data).hexdigest()

def rewrite_header(path, mutate):
    data = bytearray(path.read_bytes())
    _, length = codec.PREFIX.unpack(data[:codec.PREFIX.size])
    header = json.loads(bytes(data[codec.PREFIX.size:codec.PREFIX.size + length]).decode('utf-8'))
    mutate(header)
    encoded = json.dumps(header, separators=(',', ':')).encode('utf-8')
    data[codec.PREFIX.size:codec.PREFIX.size + length] = encoded + b' ' * (length - len(encoded))
    path.write_bytes(data)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parent / 'selftest_20261204_r1')
    args = parser.parse_args()
    root = args.output_dir.absolute()
    root.mkdir(parents=True, exist_ok=False)
    rng = random.Random(20261204)
    source_bytes = rng.randbytes(256 * 1024)
    new_data = (b'DIAGNOSTIC_NEW_DATA\x00' * 128)[:1024]
    end_data = (b'END_GROWTH\x00' * 128)[:1024]
    target_bytes = source_bytes[:65536] + new_data + source_bytes[131072:196608] + source_bytes[65536:131072] + source_bytes[196608:] + end_data
    source = root / '虚构原版.bin'
    target = root / '虚构目标.bin'
    delta = root / '虚构差分.delta'
    source.write_bytes(source_bytes)
    target.write_bytes(target_bytes)
    manifest = codec.create_delta(source, target, delta, block_size=512)
    (root / 'synthetic_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    checks = []

    def run_case(name, output, expected_error=None, *, src=source, patch=delta, meta=None, callback=None, cancelled=None, expected_existing=None):
        selected = copy.deepcopy(manifest if meta is None else meta)
        before = codec.file_sha(source)
        selected_source_before = codec.file_sha(src)
        actual = None
        result = None
        try:
            result = codec.apply_delta(src, output, patch, selected, progress=callback, cancelled=cancelled)
        except codec.PatchError as error:
            actual = error.code
        if actual != expected_error:
            raise AssertionError(f'{name}: expected {expected_error}, got {actual}')
        if codec.file_sha(source) != before or before != bytes_sha(source_bytes):
            raise AssertionError(f'{name}: source changed')
        if expected_error is None:
            if not output.is_file() or output.read_bytes() != target_bytes or result['sha256'] != bytes_sha(target_bytes):
                raise AssertionError(f'{name}: wrong output')
        elif expected_existing is not None:
            if output.read_bytes() != expected_existing:
                raise AssertionError(f'{name}: existing output was overwritten')
        elif output.exists() and output.resolve() != source.resolve():
            raise AssertionError(f'{name}: failure exposed output')
        leftovers = list(root.glob('*.miyako-part')) + list(root.glob('.*.miyako-part'))
        if leftovers:
            raise AssertionError(f'{name}: partial files retained: {leftovers}')
        selected_source_unchanged = codec.file_sha(src) == selected_source_before
        if not selected_source_unchanged and expected_error != 'SOURCE_CHANGED':
            raise AssertionError(f'{name}: selected input changed without the explicit mutation fixture')
        checks.append({'name': name, 'status': 'PASS', 'expected_error': expected_error, 'actual_error': actual, 'source_unchanged': selected_source_unchanged, 'protected_original_fixture_unchanged': True, 'external_mutation_simulated': expected_error == 'SOURCE_CHANGED', 'partial_files_remaining': 0})
    run_case('success_with_growth_and_relocated_copy', root / 'success.bin')
    wrong_source = root / '错误版本.bin'
    wrong_source.write_bytes(bytes([source_bytes[0] ^ 1]) + source_bytes[1:])
    run_case('wrong_source_hash', root / 'wrong-version-output.bin', 'SOURCE_HASH_MISMATCH', src=wrong_source)
    run_case('same_source_and_output', source, 'SAME_PATH', expected_existing=source_bytes)
    existing = root / '已有输出.bin'
    sentinel = b'DO_NOT_OVERWRITE'
    existing.write_bytes(sentinel)
    run_case('existing_output_refused', existing, 'OUTPUT_EXISTS', expected_existing=sentinel)
    damaged = root / '损坏差分.delta'
    data = bytearray(delta.read_bytes())
    data[-1] ^= 65
    damaged.write_bytes(data)
    run_case('corrupted_delta_external_hash', root / 'damaged-output.bin', 'PATCH_HASH_MISMATCH', patch=damaged)
    mismatch_target = root / '错误成品校验.delta'
    mismatch_target.write_bytes(delta.read_bytes())
    rewrite_header(mismatch_target, lambda header: header['target'].update(sha256='0' * 64))
    wrong_manifest = copy.deepcopy(manifest)
    wrong_manifest['target']['sha256'] = '0' * 64
    wrong_manifest['delta'].update(size=mismatch_target.stat().st_size, sha256=codec.file_sha(mismatch_target))
    run_case('wrong_final_hash_removes_temporary', root / 'wrong-target-output.bin', 'OUTPUT_HASH_MISMATCH', patch=mismatch_target, meta=wrong_manifest)
    for phase in ('verify_source', 'apply', 'verify_output'):
        event = threading.Event()

        def progress(current_phase, done, total, wanted=phase):
            if current_phase == wanted and done:
                event.set()
        run_case('cancel_during_' + phase, root / ('cancel-' + phase + '.bin'), 'CANCELLED', callback=progress, cancelled=event.is_set)
    race_output = root / '抢占输出.bin'

    def create_racing_file(phase, done, total):
        if phase == 'apply' and (not race_output.exists()):
            race_output.write_bytes(sentinel)
    run_case('output_appears_before_atomic_commit', race_output, 'OUTPUT_EXISTS', callback=create_racing_file, expected_existing=sentinel)
    alias = root / '原版硬链接.bin'
    os.link(source, alias)
    run_case('hardlink_alias_is_same_source', alias, 'SAME_PATH', expected_existing=source_bytes)
    malformed = root / '错误复制范围.delta'
    malformed.write_bytes(delta.read_bytes())
    raw = bytearray(malformed.read_bytes())
    _, capacity = codec.PREFIX.unpack(raw[:codec.PREFIX.size])
    operation_start = codec.PREFIX.size + capacity
    if raw[operation_start:operation_start + 1] != b'C':
        raise AssertionError('Fixture must start with COPY')
    raw[operation_start + 1:operation_start + 1 + 8] = struct.pack('<Q', len(source_bytes) + 1)
    malformed.write_bytes(raw)
    malformed_manifest = copy.deepcopy(manifest)
    malformed_manifest['delta'].update(size=malformed.stat().st_size, sha256=codec.file_sha(malformed))
    run_case('copy_range_cannot_read_outside_source', root / 'bad-copy-output.bin', 'COPY_RANGE', patch=malformed, meta=malformed_manifest)
    bad_data = root / '新增数据内部校验错误.delta'
    raw = bytearray(delta.read_bytes())
    position = operation_start
    while raw[position:position + 1] == b'C':
        position += 1 + codec.COPY.size
    if raw[position:position + 1] != b'Z':
        raise AssertionError('Fixture must contain ZDATA')
    raw[position + 1 + 8 + 8] ^= 1
    bad_data.write_bytes(raw)
    bad_data_manifest = copy.deepcopy(manifest)
    bad_data_manifest['delta'].update(size=bad_data.stat().st_size, sha256=codec.file_sha(bad_data))
    run_case('data_internal_hash_catches_corruption', root / 'bad-data-output.bin', 'DATA_CORRUPT', patch=bad_data, meta=bad_data_manifest)
    truncated = root / '截断差分.delta'
    truncated.write_bytes(delta.read_bytes()[:-1])
    truncated_manifest = copy.deepcopy(manifest)
    truncated_manifest['delta'].update(size=truncated.stat().st_size, sha256=codec.file_sha(truncated))
    run_case('truncated_instruction_cleans_temporary', root / 'truncated-output.bin', 'TRUNCATED_PATCH', patch=truncated, meta=truncated_manifest)
    mutable_source = root / '被外部修改的虚构原版.bin'
    mutable_source.write_bytes(source_bytes)

    def simulate_external_source_change(phase, done, total):
        if phase == 'verify_output' and done == total:
            with mutable_source.open('r+b') as stream:
                stream.seek(0)
                stream.write(bytes([source_bytes[0] ^ 1]))
    run_case('external_source_change_before_commit', root / 'source-changed-output.bin', 'SOURCE_CHANGED', src=mutable_source, callback=simulate_external_source_change)
    all_new = root / '虚构全新目标.bin'
    all_new.write_bytes(rng.randbytes(len(source_bytes)))
    rejected_delta = root / '拒绝完整数据差分.delta'
    try:
        codec.create_delta(source, all_new, rejected_delta, block_size=512)
    except codec.PatchError as error:
        if error.code != 'DELTA_TOO_LARGE':
            raise
    else:
        raise AssertionError('All-literal image must not be disguised as a patch')
    if rejected_delta.exists() or list(root.glob('*.building')) or list(root.glob('.*.building')):
        raise AssertionError('Rejected all-literal delta left an output or temporary')
    checks.append({'name': 'all_literal_image_rejected_as_patch', 'status': 'PASS', 'expected_error': 'DELTA_TOO_LARGE', 'actual_error': 'DELTA_TOO_LARGE', 'source_unchanged': codec.file_sha(source) == bytes_sha(source_bytes), 'partial_files_remaining': 0})
    preflight = probe_runtime()
    import tkinter as tk
    from miyako_iso_patcher import App, load_bundle
    window = tk.Tk()
    window.withdraw()
    app = App(window, bundle_dir=root / 'nonexistent-diagnostic-bundle')
    window.update_idletasks()
    if str(app.start_button.cget('state')) != 'disabled' or app.status.get() != '工具尚未装入正式补丁数据。':
        raise AssertionError('Unfrozen/absent bundle must disable patch action')
    gui_probe = {'tk_version': str(window.tk.call('info', 'patchlevel')), 'window_title': window.title(), 'widget_construction': 'PASS', 'missing_payload_start_disabled': True, 'visible_gui_tested': False, 'exe_built': False}
    window.destroy()
    for label, ready, expected in (('candidate_bundle_refused', False, 'PAYLOAD_NOT_READY'), ('different_game_source_refused', True, 'SOURCE_IDENTITY_MISMATCH')):
        folder = root / label
        folder.mkdir()
        data = copy.deepcopy(manifest)
        data['release_ready'] = ready
        (folder / 'release_manifest.json').write_text(json.dumps(data), encoding='utf-8')
        try:
            load_bundle(folder)
        except codec.PatchError as error:
            if error.code != expected:
                raise
        else:
            raise AssertionError(f'GUI bundle gate failed: {label}')
        checks.append({'name': label, 'status': 'PASS', 'expected_error': expected, 'actual_error': expected, 'source_unchanged': True, 'partial_files_remaining': 0})
    report = {'status': 'PASS', 'date': '2026-12-04', 'fixture_only': True, 'real_source_iso_read_or_modified': False, 'real_game_resources_read_or_modified': False, 'source_fixture_bytes': len(source_bytes), 'target_fixture_bytes': len(target_bytes), 'growth_bytes': len(target_bytes) - len(source_bytes), 'synthetic_delta_bytes': delta.stat().st_size, 'synthetic_delta_sha256': codec.file_sha(delta), 'build_statistics': manifest['build_statistics'], 'behavior_checks': checks, 'runtime_preflight': preflight, 'tk_probe': gui_probe, 'real_iso_generation_tested': False, 'frozen_exe_tested': False, 'game_runtime_tested': False}
    (root / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
