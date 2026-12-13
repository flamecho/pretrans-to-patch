"""Gate archived evidence, recycle exact workspaces, verify actual bin payloads."""
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import argparse
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time
import zipfile
from archive_jewelic import BASE, CASE, FINAL, HERE, NEW, OLD, SKILL, progress, sha, stamp, write_json

def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def inspect_files(root):
    result = {}
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            assert not (Path(parent) / name).lstat().st_file_attributes & 1024
        for name in files:
            path = Path(parent) / name
            result[path.relative_to(root).as_posix()] = path
    return result

def receipt_for(root, bin_path):
    matches = []
    for path in bin_path.glob('$I*'):
        raw = path.read_bytes()
        if len(raw) < 26:
            continue
        version, size, filetime = struct.unpack_from('<3Q', raw)
        start = 28 if version == 2 else 24 if version == 1 else None
        if start is None:
            continue
        original = raw[start:].decode('utf-16-le', errors='strict').split('\x00', 1)[0]
        if os.path.normcase(original) == os.path.normcase(str(root)):
            payload = path.with_name('$R' + path.name[2:])
            if payload.exists():
                matches.append({'receipt': str(path), 'receipt_sha256': sha(path), 'payload': str(payload), 'original_path': original, 'receipt_logical_bytes': size, 'deletion_filetime': filetime})
    assert len(matches) == 1, (root, 'Ambiguous/missing live receipt', matches)
    return matches[0]

def verify_protected():
    rows = read(HERE / 'protected_before.json')
    for row in rows:
        path = Path(row['path'])
        stat = path.stat()
        assert stat.st_size == row['bytes'] and stat.st_mtime_ns == row['mtime_ns'], path
        assert sha(path) == row['sha256'], path
    return len(rows)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if (HERE / 'archive_gate.json').exists():
        assert args.resume, 'Inspect previous gate/receipts before a resumed closeout.'
        assert not list(HERE.glob('recycle_intent_*.json')) and (not list(HERE.glob('recycle_shell_result_*.json'))), 'Read actual bin state before a partially executed retry.'
    plan = read(HERE / 'recycle_plan.json')
    assert [row['root'] for row in plan['targets']] == [str(OLD), str(NEW)]
    records = read(HERE / 'archive_manifest.json')['records']
    for row in records:
        destination = Path(row['destination'])
        assert destination.stat().st_size == row['bytes'] and sha(destination) == row['sha256'], destination
        if row.get('gzip'):
            with gzip.open(destination, 'rb') as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == row['source_sha256']
    protected_count = verify_protected()
    assert sha(FINAL) == '2804240396b0aab55b65cbbb0c73027f44c1a61f3d798300ae56a9cc83700954'
    with zipfile.ZipFile(FINAL) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == 26 and archive.testzip() is None
    listings = []
    for row in plan['targets']:
        root, listing = (Path(row['root']), Path(row['listing']))
        assert root.resolve() == root and root.parent == BASE
        assert sha(listing) == row['listing_sha256']
        with gzip.open(listing, 'rt', encoding='utf-8') as stream:
            rows = [json.loads(line) for line in stream]
        actual = inspect_files(root)
        assert set(actual) == {r['path'] for r in rows}
        for item in rows:
            stat = actual[item['path']].stat()
            assert (stat.st_size, stat.st_mtime_ns, stat.st_ino, stat.st_nlink) == (item['bytes'], item['mtime_ns'], item['file_id'], item['links'])
        listings.append(rows)
    scripts = []
    for path in CASE.rglob('*.py'):
        compile(path.read_text('utf-8-sig'), str(path), 'exec')
        scripts.append(str(path.relative_to(CASE)))
    subprocess.run([str(Path(os.sys.executable)), '-X', 'utf8', str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)], check=True)
    helper = SKILL / 'scripts/recycle_only_native.cs'
    if (HERE / helper.name).exists():
        assert sha(helper) == sha(HERE / helper.name)
    else:
        shutil.copyfile(helper, HERE / helper.name)
    edited = [SKILL / 'SKILL.md', SKILL / 'references/psp-authenticated-cache-and-wrap-review.md', SKILL / 'references/cases/jewelic-nightmare-psp-20261207.md', SKILL / 'references/palette-fixed-cell-font-rasterization.md', SKILL / 'references/soft-wrap-and-versioned-release.md', CASE / 'SOURCE-NOTES.md']
    snapshots = HERE / '技能说明快照'
    snapshots.mkdir(exist_ok=args.resume)
    for path in edited:
        destination = snapshots / path.relative_to(SKILL)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            assert sha(path) == sha(destination)
        else:
            shutil.copyfile(path, destination)
    if not (HERE / 'skill_edits.json').exists():
        write_json(HERE / 'skill_edits.json', {'files': [{'path': str(p), 'sha256': sha(p), 'bytes': p.stat().st_size} for p in edited]})
    gate = {'created': stamp(), 'all_passed': True, 'archive_records_verified': len(records), 'protected_files_verified': protected_count, 'all_candidate_paths_metadata_ids_verified': True, 'skill_python_snapshots_compiled': len(scripts), 'final_zip_crc_and_identity': True, 'native_helper_sha256': sha(helper), 'policy_change_authorized_or_performed': False, 'permanent_delete_allowed': False}
    if (HERE / 'archive_gate.json').exists():
        prior = read(HERE / 'archive_gate.json')
        assert all((prior[k] == v for k, v in gate.items() if k != 'created'))
    else:
        write_json(HERE / 'archive_gate.json', gate)
    progress('归档403项逐份复核、成品ZIP校验、全部保护文件与两目录文件身份检查通过；开始按精确路径逐目录移入回收站，再逐文件核对回收载荷。')
    verified, inode_hashes = ([], {})
    last = time.monotonic()
    for index, target in enumerate(plan['targets']):
        root = Path(target['root'])
        source = (HERE / 'recycle_jewelic.ps1').read_text('utf-8-sig')
        directory64 = base64.b64encode(str(HERE).encode('utf-16-le')).decode('ascii')
        source = source.replace('$here = $PSScriptRoot', "$here = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('" + directory64 + "'))")
        code = '& {\n' + source + '\n} -Index ' + str(index)
        encoded = base64.b64encode(code.encode('utf-16-le')).decode('ascii')
        completed = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', encoded], capture_output=True)
        log = (completed.stdout + completed.stderr).decode('utf-8', errors='replace')
        log_path = HERE / f'recycle_shell_log_{index}_{time.time_ns()}.txt'
        with log_path.open('x', encoding='utf-8') as output:
            output.write(log)
        if completed.returncode:
            raise RuntimeError(f'Recycle phase {index} stopped. Read preflight/intent/receipts before retry.\n{log}')
        assert not root.exists()
        preflight = read(HERE / f'recycle_preflight_{index}.json')
        bin_path = Path(preflight['binPath'])
        for before in preflight['previousEntries']:
            path = bin_path / before['name']
            assert path.exists(), (path, 'previous bin entry missing')
            if before['bytes'] is not None:
                assert path.stat().st_size == before['bytes']
        receipt = receipt_for(root, bin_path)
        write_json(HERE / f'recycle_receipt_observed_{index}.json', receipt)
        payload = Path(receipt['payload'])
        actual = inspect_files(payload)
        expected = listings[index]
        assert set(actual) == {r['path'] for r in expected}
        for number, row in enumerate(expected, 1):
            path = actual[row['path']]
            stat = path.stat()
            assert (stat.st_size, stat.st_mtime_ns, stat.st_ino, stat.st_nlink) == (row['bytes'], row['mtime_ns'], row['file_id'], row['links'])
            key = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
            if key not in inode_hashes:
                inode_hashes[key] = sha(path)
            assert inode_hashes[key] == row['sha256'], path
            with (HERE / f'recycle_file_journal_{index}.jsonl').open('a', encoding='utf-8') as journal:
                journal.write(json.dumps({'path': row['path'], 'sha256': row['sha256'], 'file_id': stat.st_ino}, ensure_ascii=False) + '\n')
            if time.monotonic() - last > 75:
                progress(f'回收载荷逐文件核对中：第{index + 1}目录已核验{number}/{len(expected)}文件；未永久删除或改变回收策略。')
                last = time.monotonic()
        count_dirs = sum((len(dirs) for _, dirs, _ in os.walk(payload)))
        assert count_dirs == target['directory_count']
        verified.append({**receipt, 'file_count': len(actual), 'directory_count': count_dirs, 'logical_bytes': sum((r['bytes'] for r in expected)), 'suffix_counts': target['suffix_counts'], 'all_file_sha256_and_ids_match': True, 'previous_bin_entries_retained': True, 'policy_changed': False})
        write_json(HERE / f'recycle_verified_{index}.json', verified[-1])
        progress(f'{root.name}已移入回收站，原路径$I凭据及匹配$R载荷、{len(actual)}文件的SHA256/身份全部通过。')
    protected_after = verify_protected()
    final = {'completed': stamp(), 'all_passed': True, 'user_accepted': True, 'runtime_tested': False, 'game_runtime_tested': False, 'targets': verified, 'file_count': sum((r['file_count'] for r in verified)), 'directory_count': sum((r['directory_count'] for r in verified)), 'logical_bytes': sum((r['logical_bytes'] for r in verified)), 'iso_count': sum((r['suffix_counts'].get('.iso', 0) for r in verified)), 'partial_count': sum((r['suffix_counts'].get('.partial', 0) for r in verified)), 'protected_files_unchanged': protected_after, 'permanent_delete_performed': False, 'recycle_policy_changed': False, 'archive_records_verified': len(records)}
    write_json(HERE / 'recycle_verification.json', final)
    closeout = CASE / 'closeout'
    closeout.mkdir()
    for path in HERE.iterdir():
        if path.is_file() and path.suffix in {'.py', '.ps1', '.cs', '.json', '.gz'}:
            shutil.copyfile(path, closeout / path.name)
    skill_files = [p for p in CASE.rglob('*') if p.is_file()]
    write_json(HERE / 'skill_snapshot_manifest.json', {'files': {str(p.relative_to(CASE)): {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in skill_files}})
    total_gib = final['logical_bytes'] / 1024 ** 3
    report = f"# Jewelic Nightmare 验收归档与清理\n\n完成：{stamp()}。用户已验收v1.0.1；原成品不重建、不覆盖、不回滚。\n\n正式补丁：{FINAL}\n\nZIP SHA256：{sha(FINAL)}\n\nEXE：{FINAL.with_suffix('') / 'Jewelic_Nightmare_SC_Patcher.exe'}\n\n技能目录：{SKILL}{_ptp_config.value('text_data_3712ef7d0f')}{HERE / '本作资料'}{_ptp_config.value('text_data_1e37f355ef')}{OLD}\n- {NEW}\n\n合计{final['file_count']}文件、{final['directory_count']}子目录、{final['logical_bytes']}逻辑字节（约{total_gib:.2f}GiB）；含{final['iso_count']}份本地构建/测试ISO与{final['partial_count']}{_ptp_config.value('text_data_9cf479f021')}{protected_after}{_ptp_config.value('input_fc7e9b79e6')}"
    (HERE / '验收归档与清理报告.md').write_text(report, 'utf-8')
    shutil.copyfile(HERE / '验收归档与清理报告.md', closeout / '验收归档与清理报告.md')
    shutil.copyfile(HERE / 'skill_snapshot_manifest.json', closeout / 'skill_snapshot_manifest.json')
    sums = ''.join((f'{sha(p)}  {p.relative_to(CASE).as_posix()}\n' for p in sorted(CASE.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS.txt'))
    (CASE / 'SHA256SUMS.txt').write_text(sums, 'utf-8')
    progress(f"验收归档与清理完成：两目录{final['file_count']}文件/{final['logical_bytes']}逻辑字节移入回收站并逐文件核验，{protected_after}保护文件保持；通用说明/本作案例及403项资料归档通过。未永久删除、未改回收策略、未运行游戏。报告：{HERE / '验收归档与清理报告.md'}")
    print(json.dumps(final, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
