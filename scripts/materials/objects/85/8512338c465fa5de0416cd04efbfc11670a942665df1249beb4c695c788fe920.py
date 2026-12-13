"""Run the release EXE against retained fixtures, with an independent ISO reader."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_5893769074 as _ptp_config
from datetime import datetime, timezone, timedelta
import importlib.util
import json
from pathlib import Path
import subprocess
W = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('prior_iso_verifier', W / 'revision_v1_1/test_member_installer.py')
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
BUILD = W / 'build_v1_2'
ROOT = BUILD / 'reference_compat_tests'
EXE = BUILD / 'reference/GarnetCradle_PSP_CHS_Patcher.exe'
OLD = W / 'build_v1_1/compat_tests'

def progress(message):
    now = datetime.now(timezone(timedelta(hours=8))).isoformat()
    print(now, message, flush=True)
    with Path(_ptp_config.value('input_6fa3176f31')).open('a', encoding='utf-8') as f:
        f.write(f'\n- {now}《ガーネット・クレイドル PSP》v1.2可视化工具验证：{message}\n')

def negatives(data):
    marker = ROOT / 'do_not_overwrite.iso'
    if not marker.exists():
        marker.write_bytes(b'do-not-overwrite')
    fake = ROOT / 'unsupported.iso'
    if not fake.exists():
        fake.write_bytes(b'CISO' + bytes(40000))
    truncated = ROOT / 'truncated.iso'
    if not truncated.exists():
        truncated.write_bytes(bytes(40000))
    blocked = ROOT / 'blocked.iso'
    partial = Path(str(blocked) + '.partial')
    if not partial.exists():
        partial.write_bytes(b'old-partial-do-not-overwrite')
    cases = [('modified_game_content', OLD / '内部未打补丁文件被改动.iso', ROOT / 'reject_content.iso'), ('missing_member', OLD / '目录路径缺失.iso', ROOT / 'reject_member.iso'), ('ambiguous_path', OLD / '目录重名.iso', ROOT / 'reject_duplicate.iso'), ('existing_output', legacy.SOURCE, marker), ('inplace', legacy.SOURCE, legacy.SOURCE), ('compressed_input_renamed_iso', fake, ROOT / 'reject_compressed.iso'), ('invalid_iso9660', truncated, ROOT / 'reject_format.iso'), ('missing_input', ROOT / 'does_not_exist.iso', ROOT / 'reject_missing.iso'), ('unsupported_extension', ROOT / 'input.cso', ROOT / 'reject_extension.iso'), ('wrong_output_extension', legacy.SOURCE, ROOT / 'output.bin'), ('missing_output_folder', legacy.SOURCE, ROOT / 'missing_folder/output.iso'), ('existing_partial', legacy.SOURCE, blocked)]
    rows = []
    for name, source, target in cases:
        if name not in ('existing_output', 'inplace'):
            assert not target.exists()
        before = legacy.digest(source) if source.exists() else None
        prior_target = target.read_bytes() if name == 'existing_output' else None
        result = subprocess.run([str(EXE), '--apply', str(source), str(target)], capture_output=True, timeout=180)
        assert result.returncode == 1, (name, result.returncode, result.stderr)
        assert (legacy.digest(source) if source.exists() else None) == before
        if prior_target is not None:
            assert target.read_bytes() == prior_target
        elif name != 'inplace':
            assert not target.exists()
        if name != 'existing_partial':
            assert not Path(str(target) + '.partial').exists()
        rows.append(dict(case=name, rejected=True, source_unchanged=True, exit_code=result.returncode))
    assert partial.read_bytes() == b'old-partial-do-not-overwrite'
    corrupt = ROOT / 'corrupt_payload.exe'
    raw = EXE.read_bytes()
    payload = (W / 'build_v1_1/members.gz').read_bytes()
    at = raw.find(payload)
    assert at > 0 and raw.find(payload, at + 1) == -1
    if not corrupt.exists():
        changed = bytearray(raw)
        changed[at + 100] ^= 1
        corrupt.write_bytes(changed)
    output = ROOT / 'reject_corrupt_payload.iso'
    result = subprocess.run([str(corrupt), '--apply', str(legacy.SOURCE), str(output)], capture_output=True, timeout=30)
    assert result.returncode == 1 and (not output.exists()) and (not Path(str(output) + '.partial').exists())
    rows.append(dict(case='corrupt_embedded_patch', rejected=True, rejected_before_output=True, exit_code=1))
    progress(f'{len(rows)}类负例均拒绝，原盘、已有输出及旧.partial保持。')
    return rows

def main():
    ROOT.mkdir(exist_ok=True)
    legacy.BUILD, legacy.ROOT, legacy.EXE = (BUILD, ROOT, EXE)
    legacy.progress = progress
    data = json.loads((OLD / 'fixtures.json').read_text('utf-8'))
    gui = json.loads((BUILD / 'reference_gui_success.json').read_text('utf-8-sig'))
    assert gui['installer_sha256'] == legacy.digest(EXE) and gui['percent'] == 100
    legacy.save(BUILD / 'baseline_smoke.json', dict(exe_sha256=legacy.digest(EXE), output=gui['output_path']))
    positives = [legacy.positive(name, Path(path)) for name, path in data.items()]
    assert positives[0]['output_sha256'] == '27860f3ae058fc6f6ff226ed7a5f45bdf1b9f02e0e13829fcb16cfe6fdc19306'
    negative_results = negatives(data)
    proof = dict(installer=EXE.name, installer_sha256=legacy.digest(EXE), positive_cases=positives, positive_count=len(positives), negative_cases=negative_results, negative_count=len(negative_results), GUI_success_button_path_tested=True, GUI_background_heartbeat_count=gui['heartbeat_count'], all_three_patched_payloads_identical_to_v1_1=True, whole_image_hash_not_used=True, independent_pycdlib_readback=True, raw_unowned_bytes_preserved=True, source_inputs_unchanged=True, game_or_emulator_launched=False, runtime_tested=False)
    legacy.save(BUILD / 'reference_release_tests.json', proof)
    print(json.dumps({k: v for k, v in proof.items() if k not in ('positive_cases', 'negative_cases')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
