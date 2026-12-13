"""Reopen the exact FD ZIP, decode native payload, and simulate manual restore."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import importlib.util
import json
import shutil
import sys
import zipfile
from fd_common import ROOT, OLD, DURABLE, SKILL, TITLE, load, save, sha, log

def import_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    record = load(ROOT / 'release_candidate.json')
    candidate = Path(record['candidate'])
    assert sha(candidate) == record['sha256']
    generic = import_file('fd_generic_zip_audit', SKILL / 'scripts/verify_patch_zip.py')
    generic_result = generic.verify(str(candidate), 'manifest.json', [])
    readback = ROOT / 'zip_readback_v0.2.0'
    assert not readback.exists(), 'Inspect an existing readback before retrying.'
    readback.mkdir()
    with zipfile.ZipFile(candidate) as archive:
        names = set(archive.namelist())
        runtime = {n for n in names if n.startswith('app/')}
        assert runtime == set(record['runtime_paths']) and len(runtime) == 3
        expected = {p.relative_to(record['stage']).as_posix() for p in Path(record['stage']).rglob('*') if p.is_file()}
        assert names == expected
        forbidden = ('zrif', 'work.bin', 'eboot', 'keystone', '.pkg', '.vpk', '.exe', '.ps1', '.bat', '.cmd', '.sqlite', 'vita3k')
        assert not [n for n in names if any((token in n.lower() for token in forbidden))]
        archive.extractall(readback)
    root = readback / 'app' / TITLE
    resources = import_file('fd_final_packaged_resource_audit', ROOT / 'verify_resources.py')
    resource_result = resources.verify(root / 'archive.psarc', 'zip')
    sys.path.insert(0, str(SKILL / 'scripts'))
    from read_vita_fself import decode_fself
    from verify_vita_fself_dump_view import audit
    raw = (root / 'Media/Modules/MonoAssembliesPSP2.suprx').read_bytes()
    elf, self_report = decode_fself(raw)
    assert elf == (ROOT / 'native_ui/MonoAssembliesPSP2.elf').read_bytes()
    view = audit(raw)
    assert view['status'] == 'PASS_STATIC_DUMP_VIEW'
    elf_path = readback / 'module_readback.elf'
    elf_path.write_bytes(elf)
    native = import_file('fd_final_packaged_native_audit', ROOT / 'verify_native_ui.py')
    native_result = native.verify(root / 'Media/Managed/Assembly-CSharp.dll', elf_path, 'zip')
    simulation = ROOT / 'manual_overlay_restore_simulation_v0.2.0'
    assert not simulation.exists()
    files = {'archive.psarc': OLD / 'dec/archive.psarc', 'Media/Managed/Assembly-CSharp.dll': OLD / 'dec/Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx': OLD / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'}
    checks = []
    for relative, source in files.items():
        before = sha(source)
        target = simulation / 'app' / TITLE / relative
        backup = simulation / 'backup' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        shutil.copy2(target, backup)
        shutil.copy2(root / relative, target)
        assert sha(target) == sha(root / relative)
        shutil.copy2(backup, target)
        assert sha(target) == before == sha(source)
        checks.append({'path': relative, 'copy_hash_equal': True, 'restore_exact': True, 'source_untouched': True, 'backup_retained': True})
    lock = load(ROOT / 'input_lock.json')
    assert sha(lock['fd_prior_patch']['path']) == lock['fd_prior_patch']['sha256']
    main_release = Path(_ptp_config.value('input_4f73b481cb'))
    assert sha(main_release) == '265ab3f6359b6e42c4b989d7e626ec70015165274be749428f1f91a5b0b7de5a'
    result = {'status': 'PASS_FINAL_FD_ZIP_STATIC_READBACK_AND_MANUAL_OVERLAY_RESTORE', 'candidate_sha256': sha(candidate), 'size': candidate.stat().st_size, 'zip_integrity_and_complete_manifest': generic_result, 'runtime_file_count': 3, 'no_external_libraries_simulator_keys_complete_game_or_installers': True, 'packaged_resource_verification': resource_result, 'packaged_native_verification': native_result, 'packaged_self_all_segments_equal_and_mirrored_view_valid': True, 'isolated_copy_restore_checks': checks, 'MAIN_and_prior_FD_releases_unchanged': True, 'live_game_directory_modified': False, 'runtime_tested': False, 'bootability_verified': False}
    save(ROOT / 'release_verification.json', result)
    save(DURABLE / 'FD发行候选_最终ZIP独立核验.json', result)
    log(_ptp_config.value('text_data_2a31ca8e3d'))
    print(json.dumps({'status': result['status'], 'sha256': result['candidate_sha256'], 'bytes': result['size']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
