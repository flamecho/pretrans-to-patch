"""Verify unpublished ZIP, parse its runtime resources, simulate manual deployment."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import hashlib
import importlib.util
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from project import ROOT, SOURCE_DLL, load, save, log, sha
from verify_resources import verify

def main():
    candidate = load(ROOT / 'build/release_candidate.json')
    archive_path = Path(candidate['candidate'])
    assert sha(archive_path) == candidate['sha256']
    generic_path = Path(_ptp_config.value('input_f1739f0492'))
    spec = importlib.util.spec_from_file_location('generic_zip_verifier', generic_path)
    generic = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generic)
    generic_result = generic.verify(str(archive_path), 'manifest.json', [])
    readback = ROOT / 'build/zip_readback_v0.1.0'
    assert not readback.exists(), 'Inspect existing readback before an interrupted verification retry.'
    readback.mkdir()
    with zipfile.ZipFile(archive_path) as z:
        names = set(z.namelist())
        runtime = {n for n in names if n.startswith('rePatch/')}
        assert runtime == set(candidate['runtime_paths'])
        assert len(runtime) == 2
        allowed_docs = {'README_简体中文.txt', 'manifest.json', 'SHA256SUMS.txt', 'docs/FONT_OFL.txt', 'docs/font_provenance.json', 'docs/TRANSLATION_LICENSE.txt', 'docs/translation_source.txt', 'docs/source_version.json', 'docs/static_verification.json'}
        assert names == runtime | allowed_docs
        forbidden = ('zrif', 'work.bin', 'eboot', 'keystone', '.pkg', '.vpk', '.exe', '.ps1', '.bat', '.cmd', '.sqlite')
        assert not [n for n in names if any((s in n.lower() for s in forbidden))]
        z.extractall(readback)
    psarc = readback / 'rePatch/PCSG01049/archive.psarc'
    dll = readback / 'rePatch/PCSG01049/Media/Managed/Assembly-CSharp.dll'
    resource_result = verify(psarc, 'zip')
    result = subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'verify_managed.ps1'), '-PatchedPath', str(dll)], capture_output=True, text=True, encoding='utf8', errors='replace')
    (ROOT / 'build/managed_zip_verification.log').write_text(result.stdout + result.stderr, encoding='utf8')
    assert result.returncode == 0, result.stderr[-3000:]
    managed_result = load(ROOT / 'build/managed_independent_verification.json')
    assert managed_result['patched_sha256'] == sha(dll)
    simulation = ROOT / 'build/deployment_simulation_v0.1.0'
    assert not simulation.exists()
    pairs = [(ROOT / 'dec/archive.psarc', psarc, 'archive.psarc'), (SOURCE_DLL, dll, 'Media/Managed/Assembly-CSharp.dll')]
    simulation_checks = []
    for source, patched, relative in pairs:
        original_hash = sha(source)
        target = simulation / 'app0' / relative
        backup = simulation / 'backup' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        shutil.copy2(target, backup)
        shutil.copy2(patched, target)
        assert sha(target) == sha(patched)
        shutil.copy2(backup, target)
        assert sha(target) == original_hash == sha(source)
        simulation_checks.append({'path': relative, 'overlay_hash_matches': True, 'manual_restore_exact': True, 'source_untouched': True, 'backup_retained': True})
    proof = {'status': 'PASS', 'candidate_sha256': sha(archive_path), 'size': archive_path.stat().st_size, 'zip': generic_result, 'runtime_member_count': 2, 'no_complete_game_keys_or_install_scripts': True, 'packaged_resources': resource_result, 'packaged_managed': managed_result, 'isolated_manual_copy_and_restore': simulation_checks, 'runtime_tested': False}
    save(ROOT / 'build/release_verification.json', proof)
    log('发行ZIP独立核验通过：CRC、路径白名单、全部文件哈希、包内文字/字库/程序及隔离覆盖恢复均通过；未操作实际游戏目录，未运行游戏。')
    print(json.dumps({'status': 'PASS', 'sha256': proof['candidate_sha256'], 'size': proof['size'], 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
