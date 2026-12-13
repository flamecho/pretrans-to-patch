"""Freeze an exact cleanup allowlist only after source/evidence archiving."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from archive_closeout import *

def file_sha(path):
    value = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()

def main():
    manifest = json.loads((ASSET / 'archive-manifest.json').read_text('utf-8'))
    assert manifest['status'] == 'archived-verified'
    for row in manifest['source_snapshots_and_evidence']:
        path = Path(row['archived'])
        if 'compressed_sha256' in row:
            assert file_sha(path) == row['compressed_sha256']
            with gzip.open(path, 'rb') as source:
                assert sha(source.read()) == row['sha256']
        else:
            assert file_sha(path) == row['sha256']
    assert file_sha(Path(manifest['durable_ledger_archive'])) == manifest['durable_ledger_sha256']
    acceptance = json.loads((ASSET / 'acceptance-and-preservation.json').read_text('utf-8'))
    protected = acceptance['protected']
    for row in protected:
        if row.get('sha256') and row.get('exists_at_closeout', True):
            assert file_sha(Path(row['path'])) == row['sha256'], row['path']
    for row in acceptance['installed']['files']:
        assert file_sha(Path(acceptance['installed']['mod_directory']) / row['path']) == row['sha256']
    targets = WORKS + [ROOT / '_deploy_eden/20261206_150858_Shinobi_v1.1.3']
    scopes = []
    listing = REPORT / '回收前逐文件清单.jsonl.gz'
    with gzip.open(listing, 'wt', encoding='utf-8', compresslevel=6) as out:
        for target in targets:
            assert target.resolve() == target and target.is_relative_to(ROOT)
            assert target.exists() and target != ROOT
            assert not target.is_symlink() and (not target.is_junction())
            assert not any((target == Path(row['path']) or target in Path(row['path']).parents for row in protected))
            files = size = dirs = 0
            for path in sorted(target.rglob('*')):
                assert not path.is_symlink() and (not path.is_junction())
                if path.is_dir():
                    dirs += 1
                elif path.is_file():
                    length = path.stat().st_size
                    out.write(json.dumps(dict(root=str(target), relative=path.relative_to(target).as_posix(), bytes=length, sha256=file_sha(path)), ensure_ascii=False) + '\n')
                    files += 1
                    size += length
            scopes.append(dict(path=str(target), files=files, bytes=size, directories=dirs))
            record(f'清理清单已冻结：{target.name}，{files}文件，{size}字节；源码/台账及必要原始输入已先归档。')
    plan = dict(user_authorized=True, user_acceptance='已验收', archive_verified=True, archive_manifest_sha256=file_sha(ASSET / 'archive-manifest.json'), targets=scopes, total_files=sum((row['files'] for row in scopes)), total_bytes=sum((row['bytes'] for row in scopes)), protected=protected, per_file_manifest=str(listing), per_file_manifest_sha256=file_sha(listing), method='Windows Recycle Bin only; refuse permanent-delete fallback', accepted_release_hash=acceptance['archive']['sha256'], installed_mod=acceptance['installed'], user_runtime_acceptance_recorded=True, agent_runtime_tested=False)
    save(REPORT / '回收计划.json', plan)
    save(ASSET / 'closeout/recycle-plan.json', plan)
    record(f"归档全部回读通过，待回收{len(scopes)}个明确目录、{plan['total_files']}个文件、{plan['total_bytes']}字节；成品、Eden、备份及保留输入均不在范围。")
if __name__ == '__main__':
    main()
