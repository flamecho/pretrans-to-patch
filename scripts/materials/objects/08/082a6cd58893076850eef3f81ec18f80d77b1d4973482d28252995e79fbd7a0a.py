from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import gzip
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_b06d47064c'))
REPORT = Path(_ptp_config.value('input_ea6ed438b8'))
SKILL = Path(_ptp_config.value('input_d504a0f48d'))
ARCHIVE = SKILL / 'assets' / 'cases' / 'sullyland-ns-20261205'
RELEASE_DIR = Path(_ptp_config.value('input_5ee600c9cf'))
RELEASE = RELEASE_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.7_简体中文字体与文字显示修复_20261204.zip'
EXPECTED_HASH = '0d457ed6e78a73f2e3bdfba24c72503a4d1f69330207e83d5e41e53c1257d31d'

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main() -> None:
    if ARCHIVE.exists():
        raise FileExistsError(ARCHIVE)
    if sha(RELEASE.read_bytes()) != EXPECTED_HASH:
        raise AssertionError('The accepted release hash changed')
    archive_rows = []

    def preserve(source: Path, destination: str, *, compress: bool=False) -> None:
        raw = source.read_bytes()
        target = ARCHIVE / destination
        if compress:
            target = target.with_name(target.name + '.gz')
            stored = gzip.compress(raw, compresslevel=9, mtime=0)
        else:
            stored = raw
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as output:
            output.write(stored)
        readback = target.read_bytes()
        restored = gzip.decompress(readback) if compress else readback
        if restored != raw:
            raise AssertionError(f'Archived source does not read back identically: {source}')
        archive_rows.append({'source': str(source), 'archive_path': target.relative_to(ARCHIVE).as_posix(), 'source_bytes': len(raw), 'source_sha256': sha(raw), 'stored_bytes': len(stored), 'stored_sha256': sha(stored), 'compression': 'gzip' if compress else None})
    sources = []
    for root, directories, files in os.walk(WORK, followlinks=False):
        directories[:] = [name for name in directories if name not in ('vendor', '__pycache__', 'build', 'unpacked', 'current_unpacked', 'source_romfs', 'current_payload')]
        for filename in files:
            source = Path(root) / filename
            relative = source.relative_to(WORK)
            if source.suffix in ('.py', '.ps1'):
                preserve(source, 'sources/workspace/' + relative.as_posix())
                sources.append(str(relative))
            elif source.suffix in ('.json', '.csv', '.jsonl', '.md'):
                preserve(source, 'evidence/workspace/' + relative.as_posix(), compress=source.stat().st_size >= 150000)
            elif source.suffix == '.png' and filename != 'systemdrawing_test.png':
                preserve(source, 'evidence/previews/' + relative.as_posix())
    parser_dir = Path(_ptp_config.value('input_d242949676'))
    for source in sorted(parser_dir.glob('*.py')):
        preserve(source, 'sources/title-parsers/' + source.name)
    preserve(Path(_ptp_config.value('input_f96c8e71fc')), 'sources/title-parsers/gstl_native.py')
    preserve(Path(__file__), 'sources/closeout/archive_sullyland_case.py')
    preserve(REPORT / 'workspace-inventory-before.json', 'closeout/workspace-inventory-before.json', compress=True)
    screenshots = ['codex-clipboard-e257e098-e118-4d24-a8d5-89d58e16ca05.png', 'codex-clipboard-03041e1b-ef21-4da6-8cb2-1f9d5eae5c6e.png']
    for name in screenshots:
        source = Path(_ptp_config.value('input_a3b9601f3d')) / name
        if source.is_file():
            preserve(source, 'evidence/user-references/' + name)
    protected_releases = []
    for path in sorted(RELEASE_DIR.iterdir()):
        if path.is_file() and 'Sullyland Nursery Rhyme' in path.name:
            protected_releases.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())})
    write_json(ARCHIVE / 'closeout' / 'protected-releases.json', protected_releases)
    write_json(REPORT / 'protected-releases.json', protected_releases)
    generic_helpers = ['scripts/_lib/uf_font.py', 'scripts/_lib/indexed_uf.py', 'scripts/_lib/indexed_uf_raster.py', 'scripts/_lib/cri_cpk_reader.py', 'scripts/cpk_stream_repack.py', 'scripts/semantic_wrap.py', 'scripts/verify_switch_patch_zip.py', 'scripts/_lib/ips_patch.py']
    dependency_rows = []
    for name in generic_helpers:
        path = SKILL / name
        dependency_rows.append({'path': str(path), 'sha256': sha(path.read_bytes()), 'bytes': path.stat().st_size})
    versions = {}
    for package in ('numpy', 'Pillow', 'fonttools', 'unicorn', 'capstone', 'jieba'):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = 'not installed in closeout interpreter; historical vendor/source record retained separately'
    font_manifest = json.loads((WORK / 'layout_v107' / 'preview' / 'Sullyland_10glyph_font_style_preview.json').read_text(encoding='utf-8-sig'))
    font_sources = []
    for row in font_manifest['font_files']:
        path = Path(row['candidate_path'])
        if sha(path.read_bytes()) != row['candidate_sha256']:
            raise AssertionError(f'Shared font source differs from its approved preview: {path}')
        font_sources.append({'path': str(path), 'sha256': row['candidate_sha256'], 'candidate': row['candidate'], 'bytes': path.stat().st_size})
    write_json(ARCHIVE / 'closeout' / 'dependencies.json', {'python_executable': sys.executable, 'python_version': sys.version, 'platform': platform.platform(), 'closeout_dependency_versions': versions, 'generic_helper_locations_and_hashes': dependency_rows, 'shared_fonts_preserved_in_place': font_sources, 'historical_sources_are_not_drop_in_builders': True, 'not_archived': ['complete game resources', 'original game executables', 'complete FFU fonts', 'keys', 'release ZIPs', 'third-party binary installations', 'raw masks and build/readback trees']})
    with zipfile.ZipFile(RELEASE) as package:
        if package.testzip() is not None:
            raise AssertionError('Accepted release ZIP CRC check failed')
        for entry in package.infolist():
            if entry.is_dir() or entry.filename.startswith('atmosphere/'):
                continue
            data = package.read(entry.filename)
            path = ARCHIVE / 'evidence' / 'package-docs' / entry.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as output:
                output.write(data)
            archive_rows.append({'source': str(RELEASE) + '!' + entry.filename, 'archive_path': path.relative_to(ARCHIVE).as_posix(), 'source_bytes': len(data), 'source_sha256': sha(data), 'stored_bytes': len(data), 'stored_sha256': sha(data), 'compression': None})
    manifest = {'schema_version': 1, 'title': 'Sullyland Nursery Rhyme', 'accepted_release_sha256': EXPECTED_HASH, 'copied_inputs': archive_rows}
    write_json(ARCHIVE / 'archive-manifest.json', manifest)
    for row in archive_rows:
        path = ARCHIVE / row['archive_path']
        stored = path.read_bytes()
        restored = gzip.decompress(stored) if row['compression'] == 'gzip' else stored
        if sha(stored) != row['stored_sha256'] or sha(restored) != row['source_sha256']:
            raise AssertionError(f'Archive validation failed: {path}')
    write_json(REPORT / 'archive-acceptance.json', {'status': 'PASS_archive_before_recycle', 'archive': str(ARCHIVE), 'archive_manifest_sha256': sha((ARCHIVE / 'archive-manifest.json').read_bytes()), 'copied_inputs': len(archive_rows), 'source_bytes': sum((row['source_bytes'] for row in archive_rows)), 'stored_bytes': sum((row['stored_bytes'] for row in archive_rows)), 'protected_releases': protected_releases, 'user_accepted': True, 'user_acceptance_date': '2026-12-05', 'runtime_tested': False})
    print(json.dumps({'archive': str(ARCHIVE), 'copied_inputs': len(archive_rows), 'stored_bytes': sum((row['stored_bytes'] for row in archive_rows)), 'protected_releases': len(protected_releases)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
