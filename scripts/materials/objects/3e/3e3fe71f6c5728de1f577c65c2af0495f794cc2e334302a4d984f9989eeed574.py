"""Archive title sources/evidence before preparing explicitly scoped recycling."""
import _ptp_source_config_2d6f900037 as _ptp_config
from datetime import datetime, timedelta, timezone
import ast
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile
ROOT = Path(_ptp_config.value('input_4ea2c1f63b'))
CLOSE = Path(__file__).resolve().parent
REPORT = CLOSE.parent
SKILL = Path(_ptp_config.value('input_a52209e404'))
CASE = SKILL / 'project-cases/yamiiro-ns-20261206'
OLD = ROOT / _ptp_config.value('input_79f4059502')
DIAG = ROOT / _ptp_config.value('input_cef555fb4c')
FILL = ROOT / _ptp_config.value('input_7b8c9f597e')
WORKSPACES = (OLD, DIAG, FILL)
TEXT_EXTENSIONS = {'.py', '.c', '.h', '.txt', '.json', '.jsonl', '.md', '.tsv', '.log', '.ps1', '.cs'}

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    entry = f'\n- {stamp} NS《闇色の魔珠》验收归档：{message}\n'
    for path in (CLOSE / '进度.md', Path(_ptp_config.value('input_e16cb01554'))):
        with path.open('a', encoding='utf-8') as target:
            target.write(entry)
    print(message, flush=True)

def safe_walk(root):
    root = root.resolve(strict=True)
    for current, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            path = Path(current) / name
            if path.is_symlink() or path.is_junction():
                raise RuntimeError(f'Reparse target: {path}')
        for name in files:
            yield (Path(current) / name)

def main():
    assert not CASE.exists()
    CASE.mkdir(parents=True)
    copied = []

    def copy(source, relative):
        target = CASE / relative
        assert target.resolve().is_relative_to(CASE.resolve()) and (not target.exists())
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        digest = sha(source)
        assert sha(target) == digest
        copied.append({'source': str(source), 'path': target.relative_to(CASE).as_posix(), 'size': target.stat().st_size, 'sha256': digest})
    progress('开始归档已验收版本的源码、诊断证据和原生字形预览，成品和Eden安装保持原样。')
    source_roots = [(OLD, 'fontlayout'), (DIAG, 'diagnostics'), (FILL, 'glyph-fill')]
    source_paths = []
    for base, label in source_roots:
        for source in sorted(base.glob('*.py')):
            copy(source, Path('sources') / label / source.name)
            source_paths.append(source)
    for source in sorted((OLD / 'repair_black_screen_20261205').glob('*.py')):
        copy(source, Path('sources/fontlayout/repair_black_screen_20261205') / source.name)
        source_paths.append(source)
    tools = {path for path in (ROOT / 'tools').glob('*yamiiro*') if path.is_file() and path.suffix in {'.py', '.c', '.tsv'}}
    pending = list(source_paths) + [p for p in tools if p.suffix == '.py']
    visited = set()
    while pending:
        source = pending.pop()
        if source in visited:
            continue
        visited.add(source)
        tree = ast.parse(source.read_text('utf-8-sig'))
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend((alias.name.split('.')[0] for alias in node.names))
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imports.append(node.module.split('.')[0])
        for name in imports:
            candidate = ROOT / 'tools' / (name + '.py')
            if candidate.is_file() and candidate not in tools:
                tools.add(candidate)
                pending.append(candidate)
    for source in sorted(tools):
        copy(source, Path('sources/tools') / source.name)
    exclusions = {'text_positions.json', 'native_strings.json', 'frozen_wording.json', 'frozen_pages.json', 'page_plans.json'}
    for base, label in source_roots:
        for source in sorted(base.glob('*')):
            if source.is_file() and source.suffix in {'.json', '.txt', '.md', '.log'}:
                if source.name not in exclusions and source.stat().st_size <= 220000:
                    copy(source, Path('evidence') / label / source.name)
    for sub in ['repair_black_screen_20261205', 'native_ready', 'fonts_ready']:
        for source in sorted((OLD / sub).glob('*')):
            if source.is_file() and source.suffix in {'.json', '.txt', '.log'} and (source.stat().st_size <= 220000):
                copy(source, Path('evidence/fontlayout') / sub / source.name)
    for filename in ('font_info_load_disasm.txt', 'font_object_disasm.txt', 'font_glyph_draw_disasm.txt'):
        assert (CASE / 'evidence/fontlayout' / filename).exists()
    for source in sorted((OLD / 'font_preview_v2').glob('*.png')):
        copy(source, Path('previews/abandoned-new-faces') / source.name)
    for source in sorted((OLD / 'font_preview_v2').glob('*.json')):
        copy(source, Path('evidence/abandoned-new-faces') / source.name)
    copy(FILL / 'B版旧字体补字_实际字库回读预览.png', Path('previews') / 'accepted-B-glyph-fill.png')
    screenshot = Path(_ptp_config.value('input_88fb1e416e'))
    if screenshot.exists():
        copy(screenshot, Path('previews') / 'diagnostic-E-mismatch-user-screenshot.png')
    copy(ROOT / 'resources/fonts/OFL.txt', Path('evidence/font-notices') / 'LXGWWenKai-OFL.txt')
    for path in (CLOSE / '用户验收记录.json', CLOSE / '受保护成品与历史包.json'):
        copy(path, Path('closeout') / path.name)
    manifest_path = CASE / 'archive_manifest.json'
    write_json(manifest_path, {'schema_version': 1, 'scope': 'title_bound_sources_and_compact_evidence_only', 'files': copied})
    for row in copied:
        assert sha(CASE / row['path']) == row['sha256']
    progress(f'技能案例归档{len(copied)}个文件并逐项核对哈希；完整文字审计另存项目归档。')
    durable = CLOSE / '本作完整文字审计与历史源码_20261206.zip'
    assert not durable.exists()
    archived = []
    with zipfile.ZipFile(durable, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for base in WORKSPACES:
            for source in safe_walk(base):
                relative = source.relative_to(base)
                if relative.parts[0] in {'database', 'resources', 'pydeps', 'baseline', '__pycache__'}:
                    continue
                include = source.suffix.lower() in TEXT_EXTENSIONS
                include |= source.suffix.lower() == '.png' and source.stat().st_size < 1000000 and ('indices' not in source.name)
                if include:
                    member = base.name + '/' + relative.as_posix()
                    archive.write(source, member)
                    archived.append({'source': str(source), 'member': member, 'sha256': sha(source), 'bytes': source.stat().st_size})
        archive.writestr('archive_index.json', json.dumps(archived, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(durable) as archive:
        assert archive.testzip() is None
        for row in archived:
            assert hashlib.sha256(archive.read(row['member'])).hexdigest() == row['sha256']
    write_json(CLOSE / '完整审计归档索引.json', {'path': str(durable), 'sha256': sha(durable), 'members': archived})
    old_temporary = ['__pycache__', 'baseline', 'final_zip_readback', 'font_inspection', 'font_preview_v1', 'font_preview_v2', 'font_research', 'fonts_ready', 'native_ready', 'overlay_simulation', 'release_stage', 'repair_black_screen_20261205', 'scripts_ready', 'text_audit']
    targets = [OLD / name for name in old_temporary] + [DIAG, FILL]
    inventory_rows = []
    filelist = CLOSE / '待回收文件逐项清单.jsonl.gz'
    with gzip.open(filelist, 'wt', encoding='utf-8') as output:
        for target in targets:
            canonical = target.resolve(strict=True)
            assert any((canonical.is_relative_to(base.resolve()) for base in WORKSPACES))
            assert not canonical.is_relative_to((ROOT / '提取结果').resolve())
            files = bytes_total = 0
            directories = 1
            for current, dirs, names in os.walk(canonical, followlinks=False):
                directories += len(dirs)
            for source in safe_walk(canonical):
                row = {'target': str(canonical), 'path': source.relative_to(canonical).as_posix(), 'bytes': source.stat().st_size, 'sha256': sha(source)}
                output.write(json.dumps(row, ensure_ascii=False) + '\n')
                files += 1
                bytes_total += row['bytes']
            inventory_rows.append({'path': str(canonical), 'files': files, 'directories': directories, 'bytes': bytes_total})
    protected_hashes = json.loads((CLOSE / '受保护成品与历史包.json').read_text('utf-8'))
    installation = json.loads((FILL / 'eden_installation.json').read_text('utf-8'))
    title_root = Path(installation['mod_root']).parent
    for name, digest in installation['installed_payloads'].items():
        path = title_root / name
        assert sha(path) == digest
        protected_hashes.append({'path': str(path), 'sha256': digest})
    originals = [OLD / 'main', OLD / 'main.flat', OLD / 'cz2_codec.dll']
    originals += list(safe_walk(OLD / 'resources')) + list(safe_walk(OLD / 'database'))
    for path in originals:
        protected_hashes.append({'path': str(path), 'sha256': sha(path)})
    gate = {'status': 'PASS', 'files': [{'path': str(manifest_path), 'sha256': sha(manifest_path)}, {'path': str(durable), 'sha256': sha(durable)}, {'path': str(filelist), 'sha256': sha(filelist)}], 'verified_skill_copies': len(copied), 'verified_durable_members': len(archived)}
    write_json(CLOSE / 'archive-gate.json', gate)
    config = {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_roots': [str(base) for base in WORKSPACES], 'archive_gate': str(CLOSE / 'archive-gate.json'), 'targets': inventory_rows, 'protected_hashes': protected_hashes, 'protected_inventory': [], 'protected_paths': [str(ROOT / '提取结果'), str(Path(installation['mod_root'])), str(Path(installation['mod_root']).parent), str(Path(installation['mod_root']).parents[2]), str(OLD / 'resources'), str(OLD / 'database'), str(OLD / 'pydeps'), str(SKILL), str(REPORT), str(Path(installation['mod_root']).parent)]}
    write_json(CLOSE / 'cleanup-manifest.json', config)
    write_json(CASE / 'reproduction-map.json', {'source_inputs_preserved_in_place': [str(path) for path in [OLD / 'resources', OLD / 'database', OLD / 'main', OLD / 'main.flat', OLD / 'cz2_codec.dll', OLD / 'pydeps']], 'full_ledgers_archive': str(durable), 'full_ledgers_archive_sha256': sha(durable), 'historical_sources': 'sources/', 'portable_helper': '../../../scripts/verify_sparse_raster_patch.py', 'warning': 'Source snapshots retain old absolute paths. Rehydrate source layout and dependencies deliberately; do not execute historical installers or rebuilds on accepted releases.'})
    progress(f"归档验证通过；已列明{len(inventory_rows)}个待回收批次，{sum((row['files'] for row in inventory_rows))}个文件，{sum((row['bytes'] for row in inventory_rows))}字节。尚未执行回收。")
    print(json.dumps({'skill_case': str(CASE), 'copied_files': len(copied), 'durable_archive': str(durable), 'durable_members': len(archived), 'cleanup_targets': len(inventory_rows), 'cleanup_bytes': sum((row['bytes'] for row in inventory_rows)), 'protected_hashes': len(protected_hashes)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
