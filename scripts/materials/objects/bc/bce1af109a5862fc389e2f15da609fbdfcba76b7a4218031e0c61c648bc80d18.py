"""Retain scoped audit/source code; classify every file before recycling roots.

Never reads, searches, restores or rebuilds delivered release ZIPs. Source games,
translation archives, shared tools and extraction output remain outside scope.
"""
import _ptp_source_config_af7950bb33 as _ptp_config
import datetime
import hashlib
import json
import os
import zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOTS = [Path(f"{_ptp_config.value('input_778b934b25')}{g}_retour") for g in ('sidea', 'sidez')]
SKILL = Path(_ptp_config.value('input_f559301b15'))
TEXT = {'.py', '.md', '.json', '.jsonl', '.txt', '.csv', '.tsv', '.ps1', '.log'}
PREVIEWS = {'preview/Blackish_House_sideA_十字字体对照.png', 'preview/Blackish_House_sideZ_十字字体对照.png', 'font_layout/正式字库样本回读.png'}
REDUNDANT_NAMES = {'story_reflowed.jsonl', 'story.jsonl', 'story_raw.jsonl', 'matching_candidates.jsonl', 'nonstory_books.json', 'loaded_component_inventory.json', 'chapter_parsed.json', 'metadata_methods.json', 'metadata_types.json', 'metadata_literals.json', 'native_method_map.json', 'native_all_game_trace.json', 'catalog_inventory.json'}
BUILD_PROOFS = {'candidate_report.json', 'candidate_acceptance.json', 'font_payload_acceptance.json'}

def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()

def retain(relative, size):
    parts = relative.parts
    if '__pycache__' in parts or relative.suffix == '.pyc':
        return (False, 'regenerable bytecode')
    if parts[0] in ('source_cache', 'wrap_deps') or parts[0].startswith('romfs_'):
        return (False, 'recoverable extraction/dependency copy; source identities retained')
    if 'baseline_before_final_metrics' in parts:
        return (False, 'superseded layout baseline; reviewed final retained')
    if parts[0] == 'build':
        return (relative.name in BUILD_PROOFS, 'build/readback audit' if relative.name in BUILD_PROOFS else 'candidate/readback/isolated restore payload')
    if parts[0] == 'font_layout' and len(parts) > 2:
        return (False, 'generated font candidate/glyph tiles')
    if relative.name in REDUNDANT_NAMES:
        return (False, 'recomputable diagnostic or superseded text baseline')
    if relative.as_posix() in PREVIEWS:
        return (True, 'approved or actual-atlas font sample')
    if relative.suffix in TEXT and (size <= 10000000 or relative.name in ('story_final.jsonl', 'story_ledger.jsonl')):
        return (True, 'source code, final ledger, correction/provenance or audit')
    return (False, 'generated binary/atlas/oversized recomputable diagnostic')

def source_retention(root):
    inventory = json.loads((root / 'source_inventory.json').read_text('utf-8'))
    version = '101' if 'sidea' in root.name else '102'
    source_checks = []
    for relative, expected in inventory['exported'].items():
        path = root / f'romfs_v{version}' / relative if relative != 'exefs/main' else root / f'source_cache/main_v{version}'
        assert path.is_file(), path
        assert path.stat().st_size == expected['bytes'], path
        assert sha_file(path) == expected['sha256'], path
        source_checks.append(dict(path=str(path), **expected, status='PASS_source_hash'))
    originals = []
    title = '[NS-JP]Blackish House sideA→ -Retour-' if 'sidea' in root.name else '[NS-JP]Blackish House ←sideZ -Retour-'
    source_root = Path(_ptp_config.value('input_2d168785f9')) / title
    assert source_root.is_dir(), source_root
    containers = sorted((p for p in source_root.iterdir() if p.suffix.lower() in ('.xci', '.nsp')))
    assert len(containers) == 2, containers
    for path in containers:
        stat = path.stat()
        originals.append(dict(kind='original_game_container', path=str(path), bytes=stat.st_size, modified_ns=stat.st_mtime_ns, retained_in_place=True, sha256=sha_file(path), identity_evidence='retained CNMT/Program/content hashes in source_inventory.json'))
    translation_paths = [Path(_ptp_config.value('input_154943053f')) if 'sidea' in root.name else Path(_ptp_config.value('input_ea7a26ff2a'))]
    for path in translation_paths:
        assert path.is_file(), path
        originals.append(dict(kind='translation_archive', path=str(path), bytes=path.stat().st_size, sha256=sha_file(path), retained_in_place=True))
    return dict(extracted_sources_verified=source_checks, original_inputs=originals)

def main():
    summaries = []
    dispositions = []
    for root in ROOTS:
        assert root.parent == Path(_ptp_config.value('input_fa68cf2e70')) and root.is_dir()
        for ancestor in (root, *root.parents):
            assert not ancestor.lstat().st_file_attributes & 1024, ancestor
        inventory = []
        for dp, dirs, files in os.walk(root, followlinks=False):
            base = Path(dp)
            for name in dirs + files:
                assert not (base / name).lstat().st_file_attributes & 1024, base / name
            for name in files:
                path = base / name
                stat = path.stat()
                assert stat.st_nlink == 1, path
                rel = path.relative_to(root)
                keep, reason = retain(rel, stat.st_size)
                inventory.append(dict(relative=rel.as_posix(), bytes=stat.st_size, modified_ns=stat.st_mtime_ns, archive=keep, reason=reason))
        tag = 'sideA' if 'sidea' in root.name else 'sideZ'
        output = HERE / f'{tag}_审订源码与验收档案.zip'
        assert not output.exists(), output
        temporary = HERE / f'{tag}_审订源码与验收档案.partial.zip'
        assert not temporary.exists(), temporary
        retained = [r for r in inventory if r['archive']]
        sources = source_retention(root)
        release = json.loads((root / 'release_acceptance.json').read_text('utf-8'))
        dispositions.append(dict(title=tag, historical_package=release['package'], known_sha256=release['zip_sha256'], known_bytes=release['zip_bytes'], disposition='user-managed; user said no restoration required', package_searched=False, restored=False, recreated=False, evidence='workspace/release_acceptance.json retained in archive'))
        with zipfile.ZipFile(temporary, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=7) as z:
            for item in sorted(retained, key=lambda x: x['relative']):
                path = root / item['relative']
                item['sha256'] = sha_file(path)
                z.write(path, item['relative'])
            manifest = dict(original_workspace=str(root), kind='audit/source archive; not a patch or source-game dump', historical_paths_only=True, files=retained, source_retention=sources)
            z.writestr('归档清单.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        with zipfile.ZipFile(temporary) as z:
            assert z.testzip() is None
            assert len(z.namelist()) == len(set(z.namelist())) == len(retained) + 1
            for item in retained:
                raw = z.read(item['relative'])
                assert len(raw) == item['bytes']
                assert hashlib.sha256(raw).hexdigest() == item['sha256']
        temporary.rename(output)
        (HERE / f'{tag}_工作区分类清单.json').write_text(json.dumps(dict(workspace=str(root), files=inventory), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        summary = dict(workspace=str(root), files=len(inventory), bytes=sum((r['bytes'] for r in inventory)), archive=str(output), archive_bytes=output.stat().st_size, archive_sha256=sha_file(output), archived_files=len(retained), archived_uncompressed_bytes=sum((r['bytes'] for r in retained)), verification='CRC and every retained file SHA-256 read back from ZIP', source_retention=sources)
        summaries.append(summary)
        print(tag, 'archived', len(retained), 'files,', output.stat().st_size, 'bytes', flush=True)
    report = dict(status='PASS_archive_before_recycle', created=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds'), archives=summaries, releases=dispositions, protected_roots=[_ptp_config.value('input_588a17a9c1'), _ptp_config.value('input_ee90c5d048'), _ptp_config.value('input_f2044545de'), _ptp_config.value('input_8eb8859a34')], workspace_roots_only_recycle_scope=[str(p) for p in ROOTS])
    (HERE / 'archive_acceptance.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
