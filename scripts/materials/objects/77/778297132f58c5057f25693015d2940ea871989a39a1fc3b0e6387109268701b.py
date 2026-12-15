"""Private, title-scoped acceptance archive; never modifies game/release bytes."""
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import argparse
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import zipfile
BASE = Path(_ptp_config.value('input_d97c4da5f6'))
OLD = BASE / _ptp_config.value('input_a76068ea17')
NEW = BASE / _ptp_config.value('input_99b79fac07')
HERE = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_ca12972699'))
CASE = SKILL / 'project-cases/jewelic-nightmare-psp-20261207'
OUT = Path(_ptp_config.value('input_58857b9dd6'))
FINAL = OUT / 'Jewelic_Nightmare_PSP_简体中文补丁_软换行修订_20261207.zip'
PRIVATE = HERE / '本作资料'

def stamp():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def progress(text):
    with Path(_ptp_config.value('input_83db6429b9')).open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(f'\n- {stamp()} Jewelic验收归档：{text}\n')
    print(text, flush=True)

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def write_json(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def snapshot(src, dest, records):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copyfile(src, dest)
    digest = sha(src)
    assert sha(dest) == digest
    records.append({'source': str(src), 'destination': str(dest), 'bytes': src.stat().st_size, 'sha256': digest})

def files_under(root):
    assert root.resolve() == root and root.parent == BASE
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            item = Path(parent) / name
            if item.lstat().st_file_attributes & 1024:
                raise RuntimeError(f'Reparse point refused: {item}')
        for name in files:
            yield (Path(parent) / name)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    assert sha(FINAL) == '2804240396b0aab55b65cbbb0c73027f44c1a61f3d798300ae56a9cc83700954'
    proof = json.loads((NEW / 'reports/final_package_proof.json').read_text('utf-8'))
    assert proof['all_passed'] and proof['actual_packaged_exe_application']
    if not args.resume:
        assert not CASE.exists() and (not PRIVATE.exists())
    CASE.mkdir(parents=True, exist_ok=args.resume)
    PRIVATE.mkdir(exist_ok=args.resume)
    acceptance = {'date': stamp(), 'user_accepted': True, 'acceptance_text': '已验收。请完善 Pretrans to Patch 技能……随后清理……移到回收站，不要永久删除。', 'accepted_zip': str(FINAL), 'sha256': sha(FINAL), 'agent_game_runtime_tested': False, 'runtime_tested': False, 'note': '用户验收和代理游戏运行实测是不同证据；历史报告保持原样。'}
    if not (HERE / 'acceptance.json').exists():
        write_json(HERE / 'acceptance.json', acceptance)
    else:
        assert args.resume and json.loads((HERE / 'acceptance.json').read_text('utf-8'))['sha256'] == acceptance['sha256']
    records = []
    for label, root in [('初版', OLD), ('软换行', NEW)]:
        for path in sorted((root / 'reports').iterdir()):
            if not path.is_file():
                continue
            dst = PRIVATE / label / 'reports' / path.name
            if path.suffix == '.jsonl':
                dst = dst.with_suffix(dst.suffix + '.gz')
                dst.parent.mkdir(parents=True, exist_ok=True)
                if not dst.exists():
                    with path.open('rb') as stream, gzip.open(dst, 'xb', compresslevel=7) as output:
                        shutil.copyfileobj(stream, output)
                with gzip.open(dst, 'rb') as stream:
                    assert hashlib.file_digest(stream, 'sha256').hexdigest() == sha(path)
                records.append({'source': str(path), 'destination': str(dst), 'source_bytes': path.stat().st_size, 'source_sha256': sha(path), 'bytes': dst.stat().st_size, 'sha256': sha(dst), 'gzip': True})
            else:
                snapshot(path, dst, records)
        for path in sorted((root / 'sources').iterdir()):
            if path.is_file() and path.suffix in {'.py', '.c', '.h', '.tsv'}:
                snapshot(path, PRIVATE / label / 'sources' / path.name, records)
                if path.suffix != '.tsv':
                    snapshot(path, CASE / 'sources' / label / path.name, records)
    for name in ['jewelic_extract.py', 'jewelic_uf.py', 'stcm2l_jewelic.py', 'crilayla_write.py']:
        snapshot(OLD / 'adapters' / name, CASE / 'sources/adapters' / name, records)
    for name in ['LICENSE', 'README.md', 'upstream_tree.json']:
        snapshot(OLD / 'adapters/sign_np' / name, CASE / 'provenance/sign_np' / name, records)
    for path in sorted((OLD / 'previews').rglob('*')):
        if path.is_file():
            snapshot(path, PRIVATE / '初版/previews' / path.relative_to(OLD / 'previews'), records)
            if path.suffix in {'.png', '.json'}:
                snapshot(path, CASE / 'font-preview' / path.relative_to(OLD / 'previews'), records)
    font_dir = BASE / 'resources/fonts/Jewelic_PSP_candidates_20261206'
    for name in ['FONT_PROVENANCE.json', 'LICENSE-SourceHanSerif.txt']:
        snapshot(font_dir / name, CASE / 'provenance' / name, records)
    for path in sorted((NEW / 'gui_source').iterdir()):
        if path.is_file() and path.suffix in {'.py', '.c', '.h', '.inc', '.ps1', '.json', '.manifest', '.in', '.txt'}:
            snapshot(path, CASE / 'sources/accepted-gui-v140' / path.name, records)
    for name in ['original_font.json', 'native_layout_proof.json', 'full_native_font_proof.json', 'native_raster_v2_proof.json', 'native_font_sample_proof.json', 'font_cmap_coverage.json', 'donor_intake.json', 'crypto_readback_proof.json', 'page_path_audit.json', 'primary_extraction_summary.json']:
        snapshot(OLD / 'reports' / name, CASE / 'evidence/initial' / name, records)
    for name in ['baseline_proof.json', 'planning_summary.json', 'review_signoff.json', 'script_revision_proof.json', 'cpk_rebuild_proof.json', 'crypto_readback_proof.json', 'final_resource_readback.json', 'build_identity.json', 'release_identity.json', 'final_package_proof.json', 'final_package_application_log.txt', 'packaged_source_build_log.txt', '软换行_前后对比.png']:
        snapshot(NEW / 'reports' / name, CASE / 'evidence/wrap' / name, records)
    for label, root in [('initial', OLD), ('wrap', NEW)]:
        for path in sorted(root.rglob('*')):
            if path.is_file() and path.relative_to(root).parts[0].startswith(('gui_', 'final_package_')):
                if path.suffix in {'.json', '.txt', '.png', '.log'} and path.stat().st_size < 4 * 1024 * 1024:
                    dst = PRIVATE / label / 'gui-history' / path.relative_to(root)
                    snapshot(path, dst, records)
    for name in ['gui_tests/gui_verification.json', 'final_package_application/gui_verification.json', 'gui_tests/canonical_完成.png', 'gui_tests/padding_完成.png']:
        snapshot(NEW / name, CASE / 'evidence/gui' / Path(name).name.replace('gui_verification', Path(name).parent.name), records)
    protected_paths = []
    for path in OUT.iterdir():
        if 'jewelic' in path.name.lower():
            protected_paths.extend([path] if path.is_file() else (p for p in path.rglob('*') if p.is_file()))
    original = Path(_ptp_config.value('input_d70dbe0de4'))
    protected_paths += [original, Path(_ptp_config.value('input_f7c18393b6'))]
    protected_paths += [p for p in font_dir.iterdir() if p.is_file()]
    protected = []
    for path in sorted(set(protected_paths)):
        stat = path.stat()
        protected.append({'path': str(path), 'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns, 'sha256': sha(path)})
    assert next((r for r in protected if r['path'] == str(original)))['sha256'] == '2b054d315ede52fb1ae58f571fdabe751ab1283adc90ad4a1b31c25fd3e9fcdf'
    if (HERE / 'protected_before.json').exists():
        assert args.resume and json.loads((HERE / 'protected_before.json').read_text('utf-8')) == protected
    else:
        write_json(HERE / 'protected_before.json', protected)
    archive_manifest = {'created': stamp(), 'records': records, 'excluded': ['game ISOs/CPKs/DNS/ELFs, binary game fonts, donor DB, crypto key libraries, compiler SDK, build caches'], 'private_corpora_directory': str(PRIVATE), 'skill_snapshot_directory': str(CASE)}
    if (HERE / 'archive_manifest.json').exists():
        assert args.resume and json.loads((HERE / 'archive_manifest.json').read_text('utf-8'))['records'] == records
    else:
        write_json(HERE / 'archive_manifest.json', archive_manifest)
    progress(f'资料归档复制并逐份校验完成，共{len(records)}项；原盘、译库、共享字体及全部交付文件哈希已冻结。开始对两个清理候选目录做逐文件清点/哈希，不移动文件。')
    last = time.monotonic()
    plans = []
    inode_hashes, hardlinks = ({}, {})
    for root in [OLD, NEW]:
        rows, dirs, types = ([], 0, Counter())
        for parent, names, files in os.walk(root):
            dirs += len(names)
        for path in sorted(files_under(root)):
            stat = path.stat()
            key = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
            if key not in inode_hashes:
                inode_hashes[key] = sha(path)
            rows.append({'path': path.relative_to(root).as_posix(), 'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns, 'file_id': stat.st_ino, 'links': stat.st_nlink, 'sha256': inode_hashes[key]})
            if stat.st_nlink > 1:
                entry = hardlinks.setdefault(str(stat.st_ino), {'links': stat.st_nlink, 'paths': []})
                entry['paths'].append(str(path))
            types[path.suffix.lower()] += 1
            if time.monotonic() - last > 75:
                progress(f'只读清点中：{root.name}已记录{len(rows)}个文件；归档及成品保持，回收未开始。')
                last = time.monotonic()
        listing = HERE / (root.name + '.files.jsonl.gz')
        with gzip.open(listing, 'xt', encoding='utf-8', compresslevel=7) as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        plans.append({'root': str(root), 'file_count': len(rows), 'directory_count': dirs, 'bytes': sum((r['bytes'] for r in rows)), 'suffix_counts': dict(types), 'listing': str(listing), 'listing_sha256': sha(listing)})
    assert all((len(row['paths']) == row['links'] for row in hardlinks.values())), 'External hardlink ownership requires review'
    write_json(HERE / 'recycle_plan.json', {'created': stamp(), 'authorized': True, 'executed': False, 'targets': plans, 'total_bytes': sum((r['bytes'] for r in plans)), 'internal_hardlinks': hardlinks, 'protected_exclusions': [str(OUT), str(BASE / '提取结果'), str(BASE / '_shared'), str(SKILL), str(HERE)], 'note': 'Only two exact title workspaces; all durable reports, releases, original ISO/DB/fonts, shared SDK/tools remain.'})
    progress(f"两个清理目录只读清点完成：{sum((r['file_count'] for r in plans))}文件，{sum((r['bytes'] for r in plans))}字节；全部清单带SHA256，归档完成后才进入回收门禁。")
if __name__ == '__main__':
    main()
