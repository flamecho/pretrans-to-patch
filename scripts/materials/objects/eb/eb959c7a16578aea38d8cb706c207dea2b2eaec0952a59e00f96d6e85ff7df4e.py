"""GHP accepted-release archival; title-specific, never launches or removes files."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone, timedelta
import argparse
import ast
import gzip
import hashlib
import importlib.metadata
import json
import os
import shutil
import sys
import zipfile
WORK = Path(_ptp_config.value('input_066886c662'))
ROOT = WORK.parent
SKILL = Path(_ptp_config.value('input_d033a8e6ea'))
BASE = ROOT / '解析报告/GHP_补译字体排版_v0.3.0_20261204'
REV = ROOT / '解析报告/GHP_字距0_v0.3.1_20261205'
CLOSE = REV / '结项归档_20261205'
ASSET = SKILL / 'project-cases/glass-heart-princess-ns-20261205'
FONT = ROOT / 'resources/fonts/GHP-font-candidates-20261204'
RELEASE = Path(_ptp_config.value('input_64190671da'))
PROGRESS = Path(_ptp_config.value('input_efecbc1885'))
SOURCE = Path(_ptp_config.value('input_8bf60334ef'))
DONOR = Path(_ptp_config.value('input_b4c368eda1'))
EXPECTED = {'0.3.1': '68cfd85947e40adf47de1693b3d5bc7e8554d33f9e36ff925f678822371d660b', '0.3.0': 'c77ebb46f1eafcede2cea07343e50fc4fb0c012d22e7266770c10d222b240fd1', '20261123': '9186366a4c3bd36c95f3fa795b2e6ca1d9066e21042e241f8107cf7be63affe9'}
CHANGED = ['SKILL.md', 'references/pipeline.md', 'references/font-replacement-workflow.md', 'references/executable-patches-and-rendered-metrics.md', 'references/stcm2l-ns-tables.md', 'references/reusable-assets.md', 'references/cases/glass-heart-princess-ns-20261204.md', 'scripts/test_gbnl64_footer.py']

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha_file(path):
    value = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()

def dump(path, value, *, fresh=False):
    with path.open('x' if fresh else 'w', encoding='utf-8', newline='\n') as target:
        json.dump(value, target, ensure_ascii=False, indent=2)
        target.write('\n')

def progress(text):
    line = f'\n- {now()}《Glass Heart Princess NS》{text}\n'
    paths = [PROGRESS]
    if WORK.exists():
        paths.append(WORK / 'progress.md')
    for path in paths:
        with path.open('a', encoding='utf-8', newline='\n') as target:
            target.write(line)

def file_record(path):
    info = path.stat()
    return {'path': str(path), 'bytes': info.st_size, 'sha256': sha_file(path)}

def inventory(directory):
    assert directory.resolve() == WORK, directory
    records = []
    directories = 0
    for current, dirs, files in os.walk(directory, followlinks=False):
        current = Path(current)
        for path in [current] + [current / name for name in dirs + files]:
            assert not path.lstat().st_file_attributes & 1024, f'Reparse point: {path}'
        directories += len(dirs)
        for name in sorted(files):
            path = current / name
            info = path.stat()
            records.append({'relative_path': path.relative_to(directory).as_posix(), 'bytes': info.st_size, 'mtime_ns': info.st_mtime_ns, 'sha256': sha_file(path)})
    return {'target': str(directory), 'files': len(records), 'directories_below_root': directories, 'bytes': sum((item['bytes'] for item in records)), 'records': sorted(records, key=lambda item: item['relative_path'])}

def validated_copy(source, target):
    assert source.is_file(), source
    if target.exists():
        assert sha_file(source) == sha_file(target), target
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    assert sha_file(source) == sha_file(target), target

def zip_check(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None, path
        names = archive.namelist()
        assert len(names) == len(set(names)), path
        records = []
        for item in archive.infolist():
            pure = PurePosixPath(item.filename)
            assert not pure.is_absolute() and '..' not in pure.parts
            assert '\\' not in item.filename and ':' not in item.filename
            if not item.is_dir():
                data = archive.read(item)
                records.append({'member': item.filename, 'bytes': len(data), 'sha256': sha_bytes(data)})
        return records

def archive_work():
    assert WORK.exists()
    assert not ASSET.exists() or not any(ASSET.iterdir())
    assert not CLOSE.exists() or not any(CLOSE.iterdir())
    ASSET.mkdir(parents=True, exist_ok=True)
    CLOSE.mkdir(exist_ok=True)
    final = json.loads((REV / 'final_verification.json').read_text(encoding='utf-8'))
    patch = Path(final['archive'])
    assert sha_file(patch) == EXPECTED['0.3.1']
    release_records = []
    for path in sorted(RELEASE.glob('*Glass Heart Princess*.zip')):
        record = file_record(path)
        assert record['sha256'] in EXPECTED.values(), path
        record['version_key'] = next((k for k, v in EXPECTED.items() if v == record['sha256']))
        release_records.append(record)
    assert {r['version_key'] for r in release_records} == set(EXPECTED)
    assert sha_file(DONOR) == 'dd9f9a7de500a33c341db357f854212ed49eb306d4b5e673e3610f8f01546cb7'
    preserved = [file_record(SOURCE), file_record(DONOR)]
    preserved += [file_record(p) for p in sorted(FONT.rglob('*')) if p.is_file()]
    progress('通用经验与本作案例已更新，尾置GBNL工具12组内存测试通过；开始归档两版源码、依赖、预览及证据。成品与原译库散列已核对，准备记录保留文件完整散列。')
    copies = [(BASE / '构建源码快照.zip', 'sources/v030_historical_sources.zip'), (BASE / '复核证据.zip', 'evidence/v030_audit_evidence.zip'), (REV / '本作修订源码.zip', 'sources/v031_spacing_sources.zip'), (BASE / '归档清单.json', 'evidence/v030_archive_manifest.json')]
    for name in ('advfont_font_comparison_v2.png', 'sysfont_font_comparison_v2.png', 'continuous_font_preview_v2.png'):
        copies.append((BASE / name, 'previews/' + name))
    copies.append((REV / '正文十字_字距6与0对比.png', 'previews/正文十字_字距6与0对比.png'))
    for name in ('spacing_change_manifest.json', 'native_layout_verification.json', 'native_layout_failures.json', 'short_final_rows.json', 'release_record.json', 'final_verification.json', 'layout_verify.log', 'package_build.log', 'package_verify.log'):
        copies.append((REV / name, 'evidence/v031/' + name))
    for name in ('正文十字_度量.json', '字距0候选_原生度量.json', '正文十字_原比例.png', '缩小字距0_原比例.png'):
        copies.append((WORK / 'body_spacing_preview_20261205' / name, 'previews/' + name))
    for name in ('LICENSE.txt', 'README.md'):
        copies.append((FONT / 'source-han-sans' / name, 'font_provenance/' + name))
    copies.append((FONT / '来源与校验.json', 'font_provenance/sources_and_hashes.json'))
    for source, relative in copies:
        validated_copy(source, ASSET / relative)
    supplements = [ROOT / 'tools' / name for name in ('repair_ffu_headers.py', 'ghp_native_wrap.S', 'build_ghp_native_wrap.py', 'a64_refs.py', 'USER_SUPPLIED_GITHUB_TOKEN.py')]
    supplements += [SKILL.parent / 'vn-custom-bytecode-text/scripts/cpk.py', SKILL / 'scripts/verify_switch_patch_zip.py']
    supplement_archive = ASSET / 'sources/supplemental_dependencies.zip'
    with zipfile.ZipFile(supplement_archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as target:
        for source in supplements:
            assert source.is_file(), source
            target.write(source, source.name)
    source_members = {}
    import_roots = set()
    for path in sorted((ASSET / 'sources').glob('*.zip')):
        source_members[path.name] = zip_check(path)
        with zipfile.ZipFile(path) as source:
            for name in source.namelist():
                if name.endswith('.py'):
                    tree = ast.parse(source.read(name).decode('utf-8-sig'), filename=name)
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Import):
                            import_roots.update((alias.name.split('.')[0] for alias in node.names))
                        elif isinstance(node, ast.ImportFrom) and node.module:
                            import_roots.add(node.module.split('.')[0])
    zip_check(ASSET / 'evidence/v030_audit_evidence.zip')
    root_sources = {}
    for filename in ('v030_historical_sources.zip', 'v031_spacing_sources.zip'):
        with zipfile.ZipFile(ASSET / 'sources' / filename) as source:
            for name in source.namelist():
                if name.startswith('title/') or filename.startswith('v031'):
                    root_sources[Path(name).name] = sha_bytes(source.read(name))
    for source in WORK.glob('*.py'):
        if source.name != Path(__file__).name:
            assert root_sources[source.name] == sha_file(source), f'Unsaved current source: {source}'
    with zipfile.ZipFile(CLOSE / '结项流程源码.zip', 'x', zipfile.ZIP_DEFLATED) as target:
        target.write(Path(__file__), Path(__file__).name)
    dump(ASSET / 'sources/source_member_hashes.json', source_members, fresh=True)
    dependencies = {'recorded_at': now(), 'python': sys.version, 'packages': {name: importlib.metadata.version(name) for name in ('Pillow', 'numpy', 'fonttools', 'jieba', 'unicorn', 'capstone', 'nsz')}, 'historical_import_roots': sorted(import_roots), 'portability': 'Snapshots contain local paths, exact addresses and old policies; not portable builders.'}
    dump(ASSET / 'sources/dependency_versions.json', dependencies, fresh=True)
    dump(CLOSE / '保留文件基线.json', {'recorded_at': now(), 'releases': release_records, 'sources_and_fonts': preserved}, fresh=True)
    acceptance = {'recorded_at': now(), 'user_accepted': True, 'accepted_version': '0.3.1', 'acceptance_basis': 'User explicitly said 已验收 and requested archival and recycling.', 'preview_approval_is_not_final_acceptance': True, 'runtime_tested': False, 'runtime_detail': 'Assistant did not run game, emulator or hardware.', 'release': next((r for r in release_records if r['version_key'] == '0.3.1')), 'recycle_scope': str(WORK), 'historical_cleanup': {'premature_cleanup_restored': True, 'files': 1139, 'bytes': 4574585568, 'restored_at': '2026-12-05 09:56:25'}, 'durable_base_archive': str(BASE), 'durable_final_archive': str(REV)}
    dump(CLOSE / '验收记录.json', acceptance, fresh=True)
    dump(ASSET / 'evidence/acceptance.json', acceptance, fresh=True)
    for source_name in ('layout_fields.jsonl', 'phrase_boundary_review.json', 'soft_wrap_changes.json'):
        with gzip.open(BASE / (source_name + '.gz'), 'rb') as source:
            digest = hashlib.sha256()
            for chunk in iter(lambda: source.read(4 * 1024 * 1024), b''):
                digest.update(chunk)
        assert digest.hexdigest() == sha_file(WORK / source_name), source_name
    evidence = json.loads((BASE / '归档清单.json').read_text(encoding='utf-8'))
    assert sha_file(BASE / '复核证据.zip') == evidence['evidence_zip_sha256']
    assert sha_file(BASE / '构建源码快照.zip') == evidence['source_snapshot_zip_sha256']
    (ASSET / 'archive-notes.md').write_text(_ptp_config.value('input_186b99bd07'), encoding='utf-8', newline='\n')
    progress(_ptp_config.value('text_data_30b5ffe196'))
    print(json.dumps({'status': 'ARCHIVED', 'skill_assets': str(ASSET), 'closeout': str(CLOSE), 'releases_preserved': len(release_records)}, ensure_ascii=False))

def preflight():
    assert WORK.exists() and ASSET.exists() and CLOSE.exists()
    verification = {}
    for path in sorted(ASSET.rglob('*.zip')):
        verification[str(path.relative_to(ASSET))] = {'files': len(zip_check(path)), 'sha256': sha_file(path)}
    import re
    links = []
    for relative in CHANGED:
        path = SKILL / relative
        if path.suffix != '.md':
            continue
        for link in re.findall('\\]\\(([^)]+)\\)', path.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'):
                continue
            target = path.parent / link.split('#')[0]
            assert target.exists(), (path, link)
            links.append({'from': relative, 'target': link})
    for name in ('v030_historical_sources.zip', 'v031_spacing_sources.zip', 'supplemental_dependencies.zip'):
        with zipfile.ZipFile(ASSET / 'sources' / name) as source:
            for item in source.infolist():
                if item.filename.endswith('.py'):
                    compile(source.read(item), item.filename, 'exec', dont_inherit=True)
    dump(CLOSE / '归档校验.json', {'status': 'PASS', 'recorded_at': now(), 'source_zips': verification, 'checked_local_links': len(links), 'changed_skill_files': [file_record(SKILL / n) for n in CHANGED], 'layout_gzip_and_source_snapshot_equality_checked': True}, fresh=True)
    for name in ('验收记录.json', '保留文件基线.json', '归档校验.json', '技能验证.log', 'GBNL工具测试.log'):
        validated_copy(CLOSE / name, ASSET / 'closeout' / name)
    progress(_ptp_config.value('text_data_33a10df54a'))
    validated_copy(WORK / 'progress.md', CLOSE / '完整工作进度.md')
    validated_copy(CLOSE / '完整工作进度.md', ASSET / 'closeout/完整工作进度.md')
    listing = inventory(WORK)
    with gzip.open(CLOSE / '清理前文件清单.json.gz', 'xb') as target:
        target.write(json.dumps(listing, ensure_ascii=False, indent=2).encode('utf-8'))
    validated_copy(CLOSE / '清理前文件清单.json.gz', ASSET / 'closeout/清理前文件清单.json.gz')
    brief = {k: v for k, v in listing.items() if k != 'records'}
    dump(CLOSE / '清理计划.json', {'recorded_at': now(), 'user_authorized': True, 'scope': brief, 'archive_verified': True, 'recycle_only': True, 'permanent_delete_forbidden': True, 'preserve': ['all release ZIPs and external user extraction', 'original game XCZ and donor ZIP', 'shared fonts/licenses', 'tools and protected extraction', 'durable reports and skill archives']}, fresh=True)
    print(json.dumps({'status': 'READY_TO_RECYCLE', **brief}, ensure_ascii=False))

def finish():
    assert not WORK.exists()
    receipt = json.loads((CLOSE / '回收站操作回执.json').read_text(encoding='utf-8-sig'))
    payload = Path(receipt['recycle_payload'])
    with gzip.open(CLOSE / '清理前文件清单.json.gz', 'rb') as source:
        planned = json.load(source)
    actual = []
    for current, dirs, files in os.walk(payload, followlinks=False):
        current = Path(current)
        for path in [current] + [current / n for n in dirs + files]:
            assert not path.lstat().st_file_attributes & 1024, path
        for name in files:
            path = current / name
            actual.append({'relative_path': path.relative_to(payload).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha_file(path)})
    expected = [{k: v for k, v in r.items() if k != 'mtime_ns'} for r in planned['records']]
    assert sorted(actual, key=lambda r: r['relative_path']) == expected, 'Recycle payload drift'
    retained = json.loads((CLOSE / '保留文件基线.json').read_text(encoding='utf-8'))
    for record in retained['releases'] + retained['sources_and_fonts']:
        assert file_record(Path(record['path'])) == {k: v for k, v in record.items() if k != 'version_key'}
    result = {'status': 'recycled_after_user_acceptance', 'verified_at': now(), 'target': str(WORK), 'files': planned['files'], 'bytes': planned['bytes'], 'directories_below_root': planned['directories_below_root'], 'recycle_payload': str(payload), 'all_recycled_file_hashes_match_inventory': True, 'original_path_absent': not WORK.exists(), 'all_preserved_release_source_and_font_hashes_unchanged': True, 'user_accepted': True, 'accepted_version': '0.3.1', 'runtime_tested': False, 'permanent_delete_used': False, 'recycle_bin_emptied': False, 'protected_extraction_touched': False, 'existing_recycle_receipts_preserved': receipt['existing_receipts_preserved'], 'recycle_quota_mb_before': receipt['quota_mb_before'], 'recycle_quota_mb_after': receipt['quota_mb_after'], 'scope': 'Only the GHP temporary work directory; originals/releases/tools/shared/durable evidence excluded.'}
    dump(CLOSE / '清理结果.json', result, fresh=True)
    old_cleanup = json.loads((BASE / '清理记录.json').read_text(encoding='utf-8'))
    old_cleanup['historical_status_before_final_acceptance'] = old_cleanup['status']
    old_cleanup['status'] = 'superseded_by_accepted_v031_closeout'
    old_cleanup['final_cleanup_receipt'] = str(CLOSE / '清理结果.json')
    old_cleanup['user_accepted'] = True
    dump(BASE / '清理记录.json', old_cleanup)
    dump(REV / '清理记录.json', result, fresh=True)
    for name in ('清理计划.json', '回收站操作回执.json', '清理结果.json', '回收站预检查.json', 'recycle_ghp_workspace.ps1', 'recycle_only_native.cs', '成品结项复核.log', '结项执行.py'):
        validated_copy(CLOSE / name, ASSET / 'closeout' / name)
    report = f"# GHP v0.3.1 验收归档与清理完成记录\n\n记录时间：{now()}。用户已明确验收v0.3.1，并授权先归档后清理。`user_accepted: true`；助手未运行游戏、模拟器或实机，`runtime_tested: false`。\n\n成品保留：`{next((r['path'] for r in retained['releases'] if r['version_key'] == '0.3.1'))}`。\nSHA-256：`{EXPECTED['0.3.1']}`；大小26,117,884字节。v0.3.0与2026-11-23旧成品、用户在输出目录的解压文件夹均保留。没有回滚、覆盖或还原成原版。\n\n技能目录：`{SKILL}{_ptp_config.value('text_data_1ccc40d011')}{ASSET}{_ptp_config.value('text_data_e408eb2f6b')}{WORK}`整体移入Windows回收站：{planned['files']:,}个文件，{planned['bytes']:,}字节，根目录下{planned['directories_below_root']:,}{_ptp_config.value('text_data_bcfc6e3666')}{receipt['quota_mb_before']:,} MB提高至{receipt['quota_mb_after']:,} MB；永久删除开关仍为关闭。原有{receipt['existing_receipts_preserved']}{_ptp_config.value('text_data_6bad63ea62')}"
    (CLOSE / '结项报告.md').write_text(report, encoding='utf-8', newline='\n')
    validated_copy(CLOSE / '结项报告.md', ASSET / 'closeout/结项报告.md')
    for path in (BASE / '交付报告.md', REV / '交付报告.md'):
        with path.open('a', encoding='utf-8', newline='\n') as target:
            target.write(f"{_ptp_config.value('text_data_b66c072f39')}{planned['files']:,}文件、{planned['bytes']:,}字节；全部回收文件散列匹配。原游戏/译库、共享字体许可、工具、所有成品及持久报告均保留且保留文件散列不变。此前过早清理及还原记录保留为历史。结项详见`{CLOSE / '结项报告.md'}`。用户验收不改变助手未运行游戏的事实，`runtime_tested: false`。\n")
    current = REV / '交付报告.md'
    text = current.read_text(encoding='utf-8')
    text = text.replace(_ptp_config.value('original_text_20fa4d1f14'), _ptp_config.value('replacement_text_943b703cf5'))
    text = text.replace(_ptp_config.value('original_text_fb673238a2'), _ptp_config.value('replacement_text_885c5bf555'))
    current.write_text(text, encoding='utf-8', newline='\n')
    validated_copy(REV / '交付报告.md', ASSET / 'closeout/最终交付报告.md')
    manifest = []
    for path in sorted(ASSET.rglob('*')):
        if path.is_file():
            manifest.append({'path': path.relative_to(ASSET).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha_file(path)})
    dump(ASSET / 'archive_manifest.json', {'recorded_at': now(), 'files': manifest, 'user_accepted': True, 'runtime_tested': False}, fresh=True)
    for item in manifest:
        path = ASSET / item['path']
        assert path.stat().st_size == item['bytes'] and sha_file(path) == item['sha256']
    validated_copy(ASSET / 'archive_manifest.json', CLOSE / '技能案例归档清单.json')
    progress(f"验收结项完成：技能通用经验/案例/源码/证据已归档并逐文件核验，仅本作临时工作目录{planned['files']}文件/{planned['bytes']}{_ptp_config.value('text_data_37a19f4976')}{CLOSE / '结项报告.md'}。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('archive', 'preflight', 'finish'))
    args = parser.parse_args()
    {'archive': archive_work, 'preflight': preflight, 'finish': finish}[args.phase]()
