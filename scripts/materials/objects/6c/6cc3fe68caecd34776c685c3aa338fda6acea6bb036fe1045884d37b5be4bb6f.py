"""One-off DistortedCode closeout copier; no deletion or release writes."""
import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import ast
import gzip
import hashlib
import json
import os
import shutil
WORK = Path(_ptp_config.value('input_31d38f3e2e'))
SKILL = Path(_ptp_config.value('input_54a27cd8ef'))
CASE = SKILL / 'project-cases/distortedcode-ns-20261204'
REPORT = Path(_ptp_config.value('input_52d66241df'))
TOOLS = Path(_ptp_config.value('input_a3895c757f'))
EXTRACT = Path(_ptp_config.value('input_cc175a2c82'))

def digest(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    manifest_path = CASE / 'archive-manifest.json'
    assert not manifest_path.exists(), 'Inspect existing archive before retrying'
    entries = []

    def store(source, target, compressed=False, kind='historical-source'):
        source, target = (Path(source), Path(target))
        assert source.is_file() and (not target.exists()), (source, target)
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = source.read_bytes()
        stored = gzip.compress(raw, compresslevel=9, mtime=0) if compressed else raw
        with target.open('xb') as stream:
            stream.write(stored)
        check = target.read_bytes()
        assert check == stored
        assert (gzip.decompress(check) if compressed else check) == raw
        entries.append({'path': str(target), 'source': str(source), 'kind': kind, 'compression': 'gzip' if compressed else 'none', 'size': len(stored), 'sha256': digest(stored), 'source_size': len(raw), 'source_sha256': digest(raw)})
    for source in sorted(WORK.glob('*.py')):
        store(source, CASE / 'sources/workspace' / source.name)
    tools = ['distortedcode_font.py', 'distortedcode_layout.py', 'distortedcode_ui.py', 'distortedcode_wrap.S', 'shini_font_layout.py', 'prepare_distortedcode.py', 'verify_distortedcode_repair.py', 'build_distortedcode_zh.py', 'build_ghp_native_wrap.py', 'a64_refs.py', 'ghp_display_translations.py', 'night_ns_resources.py']
    for name in tools:
        store(TOOLS / name, CASE / 'sources/tools' / name)
    for name in ('gss_lsdarc.py', 'gss_scr3.py'):
        store(EXTRACT / '_lib' / name, CASE / 'sources/extraction-codecs' / name)
    for name in ('soft_wrap_overrides.json',):
        store(WORK / name, CASE / 'evidence' / (name + '.gz'), True, 'lossless-audit')
    store(WORK / 'audit/soft_wrap_audit.json', CASE / 'evidence/soft_wrap_audit.json.gz', True, 'lossless-audit')
    store(WORK / '进度记录.md', CASE / 'evidence/task-progress-final.md', kind='progress')
    store(WORK / 'audit/previous_release_members.txt', CASE / 'evidence/previous_release_members.txt', kind='release-evidence')
    for source in sorted((WORK / 'font_preview').iterdir()):
        if source.is_file():
            store(source, CASE / 'evidence/font-preview' / source.name, kind='font-comparison')
    for version in ('1.0.3', '1.0.4', '1.0.5'):
        root = WORK / ('build_v' + version)
        store(root / 'patch_summary.json', CASE / 'evidence' / ('patch_summary_v' + version + '.json'), kind='release-evidence')
    root = WORK / 'build_v1.0.5'
    store(root / 'translation_events.json', CASE / 'evidence/translation_events_v1.0.5.json.gz', True, 'translation-provenance')
    for source in sorted((root / 'patch').iterdir()):
        if source.is_file():
            store(source, CASE / 'evidence/release-metadata' / source.name, kind='release-evidence')
    store(root / 'chillround_preview.png', CASE / 'evidence/final-sentence-preview.png', kind='font-comparison')
    source_root = WORK / 'source'
    for source in sorted(source_root.rglob('*')):
        assert not source.is_symlink() and (not source.lstat().st_file_attributes & 1024)
        if source.is_file():
            store(source, REPORT / 'source-cache' / source.relative_to(source_root), kind='preserved-source-cache')
    candidates = [root / name for name in ('main', 'main.flat', 'FONTMARU.bin', 'RUBYFILE.bin', 'SOFKEY.bin', 'UNICODE_SJIS.bin', 'title.txt')]
    candidates += list((root / 'resources').iterdir())
    source_index = {p.name: p for p in source_root.rglob('*') if p.is_file()}
    for source in candidates:
        original = source_index.get(source.name)
        if original is None or digest(original.read_bytes()) != digest(source.read_bytes()):
            store(source, REPORT / 'source-cache/final-prepared-variants' / source.name, kind='preserved-prepared-variant')
    audit = json.loads((WORK / 'audit/soft_wrap_audit.json').read_text(encoding='utf-8'))
    optional = [e for e in audit['changed_entries'] if e['status'] == 'optional_semantic_split']
    summary = {'counts': audit['counts'], 'method': audit['method'], 'optional_uneven_width_difference_at_least_8': sum((abs(e['line_widths_cells'][0] - e['line_widths_cells'][1]) >= 8 for e in optional)), 'repeat_phrase_example': next((e for e in audit['changed_entries'] if e['script'] == 'OCC022' and e['ids'] == [703, 705])), 'user_accepted': True, 'user_acceptance_date': '2026-12-04', 'runtime_tested': False}
    dump(CASE / 'evidence/wrap-summary.json', summary)
    deps = {'purpose': 'Reference snapshots, not a portable or generic builder', 'python': 'CPython 3.13; imported extension modules must match the interpreter ABI', 'packages': ['Pillow', 'fontTools', 'jieba (wrap planner)', 'numpy (comparison previews)', 'pycryptodome (source extraction)', 'unicorn (historical verifier only)'], 'retained_external_roots': [str(EXTRACT), str(TOOLS), str(SKILL / 'dependencies/python/cp313-win_amd64')], 'historical_paths_may_be_missing': True, 'source_input': 'Historical XCI path is absent at closeout; verified source cache retained in report/source-cache', 'rebuild_note': 'Restore input cache in a new workspace, decompress required evidence, adapt script roots/output/version, verify inputs, and use --reuse-prepared. Do not run historical builders in-place or overwrite accepted releases.', 'runtime_tested': False, 'imports_by_source': {}}
    for source in sorted((CASE / 'sources').rglob('*.py')):
        tree = ast.parse(source.read_text(encoding='utf-8-sig'))
        deps['imports_by_source'][source.relative_to(CASE).as_posix()] = sorted({n.module if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in (n.names if isinstance(n, ast.Import) else [None])} - {None})
    dump(CASE / 'closeout/dependencies.json', deps)
    dump(manifest_path, {'date': '2026-12-04', 'entries': entries, 'no_original_game_payloads_in_skill': True, 'raw_source_cache_outside_skill': str(REPORT / 'source-cache')})
    for entry in entries:
        payload = Path(entry['path']).read_bytes()
        assert len(payload) == entry['size'] and digest(payload) == entry['sha256']
    print(json.dumps({'archived_members': len(entries), 'stored_bytes': sum((e['size'] for e in entries)), 'skill_archive_bytes': sum((e['size'] for e in entries if Path(e['path']).is_relative_to(CASE))), 'preserved_source_cache_files': sum((e['kind'] == 'preserved-source-cache' for e in entries)), 'manifest': str(manifest_path)}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
