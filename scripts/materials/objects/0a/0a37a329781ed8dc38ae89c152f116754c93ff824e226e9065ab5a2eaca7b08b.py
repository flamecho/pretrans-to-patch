"""Preserve accepted source/evidence before recycling only its isolated work tree."""
import _ptp_source_config_e4007157ff as _ptp_config
from hashlib import sha256
import json
from pathlib import Path
import shutil
import stat
import zipfile
BASE = Path(_ptp_config.value('input_7f00666fcf')).resolve()
WORK = BASE / _ptp_config.value('input_f2adfa852c')
E = BASE / '解析报告' / '[JP]Luckydog1+badegg_提取记录_20261211'
ARCHIVE = BASE / '_shared' / 'archives' / 'luckydog1badegg_accepted_20261211'
TOOLS = Path(__file__).resolve().parent
EXPECTED_ISO = '231652e03d5ab2194a21ae4d490a5a1ede08b516dc073a1234769633d363bc1d'

def digest(path):
    h = sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(data)
    return h.hexdigest()

def save(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)

def main():
    assert WORK.resolve() == WORK and WORK.parent == BASE and (WORK.name == _ptp_config.value('input_f2adfa852c'))
    nodes = list(WORK.rglob('*'))
    assert not any((p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT for p in [WORK, *nodes]))
    files = sorted((p for p in nodes if p.is_file()), key=str)
    inventory = [{'path': str(p.relative_to(WORK)), 'bytes': p.stat().st_size} for p in files]
    save(E / 'cleanup_inventory.json', inventory)
    original = Path(_ptp_config.value('input_a1ca2f2ab7'))
    held = Path(_ptp_config.value('input_568ff2ebe5'))
    source_iso = WORK / 'source' / 'ld1_badegg.iso'
    dest_iso = ARCHIVE / 'ld1_badegg.iso'
    if not dest_iso.exists():
        shutil.copyfile(source_iso, dest_iso)
    assert dest_iso.stat().st_size == source_iso.stat().st_size == 6238339072
    assert digest(dest_iso) == digest(source_iso) == EXPECTED_ISO
    print('Retained ISO verified', flush=True)
    retained = [p for p in files if p.relative_to(WORK).parts[0] not in ('source', 'windows_packages')]
    bundle = ARCHIVE / '复现工具与分析材料.zip'
    if not bundle.exists():
        with zipfile.ZipFile(bundle, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in retained:
                z.write(p, p.relative_to(WORK).as_posix())
    manifest = []
    with zipfile.ZipFile(bundle) as z:
        assert set(z.namelist()) == {p.relative_to(WORK).as_posix() for p in retained}
        for p in retained:
            name = p.relative_to(WORK).as_posix()
            original_hash = digest(p)
            h = sha256()
            with z.open(name) as f:
                for block in iter(lambda: f.read(1024 * 1024), b''):
                    h.update(block)
            assert h.hexdigest() == original_hash
            manifest.append({'member': name, 'bytes': p.stat().st_size, 'sha256': original_hash})
        assert z.testzip() is None
    save(ARCHIVE / 'archive_members.json', manifest)
    for p in WORK.glob('*.py'):
        dst = TOOLS / p.name
        if not dst.exists():
            shutil.copyfile(p, dst)
        assert digest(p) == digest(dst)
    receipt = {'status': 'PASS_ARCHIVE_AND_ACCEPTED_OUTPUTS', 'user_accepted': True, 'user_authorized_cleanup': True, 'date': '2026-12-11', 'cleanup_target': str(WORK), 'file_count': len(files), 'bytes': sum((x['bytes'] for x in inventory)), 'original_rar_currently_at_recorded_paths': original.exists() or held.exists(), 'original_rar_policy': 'No search, restore or move; source absence recorded. Extracted ISO retained as source.', 'retained_iso': {'path': str(dest_iso), 'bytes': dest_iso.stat().st_size, 'sha256': EXPECTED_ISO}, 'retained_tools_archive': {'path': str(bundle), 'bytes': bundle.stat().st_size, 'sha256': digest(bundle), 'members': len(manifest), 'all_member_hashes_verified': True}, 'protected': [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in (BASE / '提取结果' / '[JP]Luckydog1+badegg.txt', BASE / '解析报告' / '[JP]Luckydog1+badegg_提取报告.md')], 'method': 'Windows IFileOperation recycle-only callback; no permanent deletion; verify recycle metadata'}
    save(E / 'cleanup_plan.json', receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
