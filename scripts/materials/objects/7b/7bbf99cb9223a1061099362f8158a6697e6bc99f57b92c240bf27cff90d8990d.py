"""Archive accepted work and bind the exact recycling scope."""
import _ptp_source_config_e4007157ff as _ptp_config
from hashlib import sha256
import json
from pathlib import Path
import shutil
import stat
import zipfile
BASE = Path(_ptp_config.value('input_2ee46fd7ca')).resolve()
WORK = BASE / _ptp_config.value('input_9fc761869f')
E = BASE / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
A = BASE / '_shared' / 'archives' / 'gian_world_accepted_20261211'

def digest(p):
    h = sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def save(p, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if p.exists():
        assert p.read_bytes() == data, p
    else:
        p.write_bytes(data)

def main():
    assert WORK.resolve() == WORK and WORK.parent == BASE
    nodes = [WORK, *WORK.rglob('*')]
    assert not any((p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT for p in nodes))
    files = sorted((p for p in nodes if p.is_file()), key=str)
    inventory = [{'path': str(p.relative_to(WORK)), 'bytes': p.stat().st_size} for p in files]
    save(E / 'cleanup_inventory.json', inventory)
    checkpoint = json.loads((E / 'checkpoint.json').read_text(encoding='utf-8-sig'))
    manifest = json.loads((E / 'final_artifacts_manifest.json').read_text(encoding='utf-8-sig'))
    for item in manifest['files']:
        p = Path(item['path'])
        assert p.stat().st_size == item['bytes'] and digest(p) == item['sha256'], p
    source = Path(checkpoint['source'])
    if source.exists():
        assert source.stat().st_size == checkpoint['bytes'] and digest(source) == checkpoint['sha256']
    A.mkdir(parents=True, exist_ok=True)
    source_iso = Path(checkpoint['iso']['path'])
    dest_iso = A / source_iso.name
    if not dest_iso.exists():
        shutil.copyfile(source_iso, dest_iso)
    assert digest(dest_iso) == digest(source_iso) == checkpoint['iso']['sha256']
    retained = [p for p in files if p.relative_to(WORK).parts[0] != 'outer']
    bundle = A / '复现工具与分析材料.zip'
    if not bundle.exists():
        with zipfile.ZipFile(bundle, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in retained:
                z.write(p, p.relative_to(WORK).as_posix())
    members = []
    with zipfile.ZipFile(bundle) as z:
        assert set(z.namelist()) == {p.relative_to(WORK).as_posix() for p in retained}
        for p in retained:
            name = p.relative_to(WORK).as_posix()
            h = sha256()
            with z.open(name) as f:
                for b in iter(lambda: f.read(1024 * 1024), b''):
                    h.update(b)
            assert h.hexdigest() == digest(p)
            members.append({'member': name, 'bytes': p.stat().st_size, 'sha256': h.hexdigest()})
        assert z.testzip() is None
    save(A / 'archive_members.json', members)
    for p in WORK.glob('*.py'):
        dst = Path(__file__).parent / p.name
        if not dst.exists():
            shutil.copyfile(p, dst)
        assert digest(p) == digest(dst)
    for name in ('checkpoint.json',):
        dst = E / ('accepted_extraction_' + name)
        if not dst.exists():
            shutil.copyfile(E / name, dst)
        assert digest(E / name) == digest(dst)
    report = BASE / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取报告.md'
    historical = E / 'accepted_extraction_report.md'
    if not historical.exists():
        shutil.copyfile(report, historical)
    assert digest(report) == digest(historical)
    plan = {'status': 'PASS_ARCHIVE_AND_ACCEPTED_OUTPUTS', 'user_accepted': True, 'user_authorized_cleanup': True, 'date': '2026-12-11', 'cleanup_target': str(WORK), 'file_count': len(files), 'bytes': sum((i['bytes'] for i in inventory)), 'original_source': {'path': str(source), 'present_at_recorded_path': source.exists(), 'bytes': checkpoint['bytes'], 'sha256': checkpoint['sha256'], 'policy': 'User-managed if absent; no search, restore or move. Inner ISO retained.'}, 'retained_iso': {'path': str(dest_iso), 'bytes': dest_iso.stat().st_size, 'sha256': digest(dest_iso)}, 'retained_tools_archive': {'path': str(bundle), 'bytes': bundle.stat().st_size, 'sha256': digest(bundle), 'members': len(members), 'all_member_hashes_verified': True}, 'protected': [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in (BASE / '提取结果' / '[JP]ジャンのためなら世界を壊す.txt', report)], 'method': 'Windows IFileOperation recycle-only callback; no permanent deletion'}
    save(E / 'cleanup_plan.json', plan)
    print(json.dumps(plan, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
