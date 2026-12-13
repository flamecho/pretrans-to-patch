"""Read back the native-only repair, installed app and EOL regression checks.

Does not start or alter the emulator, game, saves, configuration or packages.
Only new audit records are written outside the installed game directory.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import sys
import zipfile
from project import DEPS, DURABLE, WORK, log, save, sha
from title_psarc import Psarc
sys.path.insert(0, str(DEPS))
import UnityPy
from build_translated_resources import native_bytes

def script_bytes(obj):
    return obj.read_typetree()['m_Script'].encode('utf-8', errors='surrogateescape')

def main():
    diagnostic = DURABLE / 'Vita3K启动排查_20261205'
    output = diagnostic / '原生CRLF资源修复_安装独立复核.json'
    assert not output.exists(), 'Retain previous audit evidence; do not overwrite.'
    record = json.loads((diagnostic / '原生CRLF资源修复_安装记录.json').read_text('utf-8'))
    app = Path(record['game_directory'])
    source = WORK / 'dec'
    package = Path(record['package']['path'])
    log(_ptp_config.value('text_data_80da71a826'))
    assert sha(package) == record['package']['sha256']
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert archive.testzip() is None
        manifest = json.loads(archive.read('manifest.json'))
        for row in manifest['files']:
            payload = archive.read(row['path'])
            assert len(payload) == row['size']
            assert hashlib.sha256(payload).hexdigest() == row['sha256']
        runtime = manifest['runtime_whitelist']
        assert len(runtime) == 1 and runtime[0].endswith('/archive.psarc')
        assert [n for n in names if n.startswith('app/')] == runtime
        assert not any((n.lower().endswith(('.dll', '.suprx', '.exe', '.bin', '.py', '.ps1', '.bat')) for n in names))
        archive_payload = archive.read(runtime[0])
    assert hashlib.sha256(archive_payload).hexdigest() == sha(app / 'archive.psarc') == record['after']['archive.psarc']
    source_files = {p.relative_to(source).as_posix(): p for p in source.rglob('*') if p.is_file()}
    installed_files = {p.relative_to(app).as_posix(): p for p in app.rglob('*') if p.is_file()}
    assert set(source_files) == set(installed_files), 'App file inventory differs.'

    def hash_pair(relative):
        return {'path': relative, 'source_sha256': sha(source_files[relative]), 'installed_sha256': sha(installed_files[relative])}
    with ThreadPoolExecutor(max_workers=2) as pool:
        hashes = list(pool.map(hash_pair, sorted(source_files)))
    differences = [r for r in hashes if r['source_sha256'] != r['installed_sha256']]
    assert [r['path'] for r in differences] == ['archive.psarc'], differences
    for relative, digest in manifest['required_original_program'].items():
        assert sha(app / relative) == sha(source / relative) == digest
    for relative in ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll']:
        assert sha(Path(record['backup']) / relative) == record['before'][relative]
    actual_psarc = Psarc(app / 'archive.psarc')
    original_psarc = Psarc(source / 'archive.psarc')
    assert actual_psarc.names == original_psarc.names
    for name in actual_psarc.names:
        if name != 'Media/resources.assets':
            assert actual_psarc.read(name) == original_psarc.read(name)
            assert actual_psarc.blocks(actual_psarc.byname[name]) == original_psarc.blocks(original_psarc.byname[name])
    resource = actual_psarc.read('Media/resources.assets')
    gate_path = WORK / 'diagnostic_texture_resource_20261205/crlf_repair_independent_verification.json'
    gate = json.loads(gate_path.read_text('utf-8'))
    assert gate['status'] == 'PASS_STATIC_NATIVE_CRLF_READBACK'
    assert gate['archive_sha256'] == sha(app / 'archive.psarc')
    assert gate['resource_sha256'] == hashlib.sha256(resource).hexdigest()
    actual_env = UnityPy.load(resource)
    original_env = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    font_env = UnityPy.load(str(WORK / 'complete_font/resources.assets'))
    actual = {o.path_id: o for o in actual_env.objects}
    original = {o.path_id: o for o in original_env.objects}
    fonts = {o.path_id: o for o in font_env.objects}
    ledger = json.loads((WORK / 'script_build_ledger.json').read_text('utf-8'))
    counts = Counter()
    for row in ledger:
        pid = row['path_id']
        raw = script_bytes(actual[pid])
        assert raw.startswith(b'\xff\xfe')
        text = raw[2:].decode('utf-16le')
        source_text = script_bytes(original[pid])[2:].decode('utf-16le')
        assert text.count('\r\n') == text.count('\r') == text.count('\n') > 0
        assert text.endswith('\r\n') == source_text.endswith('\r\n')
        assert native_bytes(Path(row['path']).read_text('utf-8')) == raw
        assert native_bytes(text) == raw, 'CRLF encoding must be idempotent.'
        counts['scripts'] += 1
        counts['crlf'] += text.count('\r\n')
        counts['unterminated_final_line'] += not text.endswith('\r\n')
    try:
        native_bytes('unexpected\rcarriage_return')
    except ValueError:
        pass
    else:
        raise AssertionError('Bare CR must be rejected.')
    for pid in (10, 4384):
        assert actual[pid].get_raw_data() == fonts[pid].get_raw_data()
    assert counts['scripts'] == gate['target_scripts'] == 1046
    assert counts['crlf'] == gate['repaired_crlf'] == 1195282
    assert counts['unterminated_final_line'] == 171
    report = {'status': 'PASS_INSTALLED_NATIVE_RESOURCE_ONLY_STATIC_READBACK', 'at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'game_directory': str(app), 'package': str(package), 'package_sha256': sha(package), 'package_bytes': package.stat().st_size, 'installed_files': len(hashes), 'unchanged_files_against_original': len(hashes) - 1, 'differences_against_original': differences, 'package_crc_manifest_and_single_runtime_payload_verified': True, 'original_dll_native_module_and_eboot_restored_verified': True, 'preinstallation_backups_verified': True, 'installed_archive_equals_packaged_payload': True, 'installed_script_counts': dict(counts), 'original_unterminated_final_line_preserved': True, 'approved_font_and_texture_byte_identical': True, 'other_psarc_members_and_compressed_blocks_identical_to_source': True, 'historical_builder_native_eol_regression': {'all_ledger_payloads_equal_installed': 1046, 'crlf_idempotent': True, 'bare_cr_rejected': True, 'historical_full_builder_executed': False}, 'semantic_verification_reused_by_exact_archive_and_resource_hash': str(gate_path), 'frozen_display_fields_previously_reparsed': gate['frozen_display_fields_reparsed_exact'], 'runtime_tested': False, 'bootability_verified': False, 'full_ui_localization_complete': False, 'next_step': 'User tests current installed resource-only candidate before further program-resident UI work.', 'file_hashes': hashes}
    save(output, report)
    log(f"最终安装只读复核通过：{len(hashes)}个文件中仅archive.psarc不同于原版，其余{len(hashes) - 1}{_ptp_config.value('text_data_9e001a721d')}")
    print(json.dumps({k: v for k, v in report.items() if k != 'file_hashes'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
