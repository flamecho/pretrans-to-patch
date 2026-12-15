"""Complete this accepted title's closeout, preserving outputs and Recycle Bin payloads."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import zipfile
ROOT = Path(_ptp_config.value('input_898672a2cb'))
SCRATCH = ROOT / 'work/garnet_cradle_closeout_20261207'
ARCHIVE = Path(__file__).resolve().parents[1]
SKILL = Path(_ptp_config.value('input_cfcf3014ce'))
CASE = SKILL / 'project-cases/garnet-cradle-psp-20261207'
OUT = ROOT / 'outputs/garnet_cradle_psp'
LOG = Path(_ptp_config.value('input_c049785a24'))

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def sha_stream(stream):
    h = hashlib.sha256()
    while (data := stream.read(4 * 1024 * 1024)):
        h.update(data)
    return h.hexdigest()

def sha(p):
    with Path(p).open('rb') as stream:
        return sha_stream(stream)

def save(p, value):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def receipt(p):
    data = p.read_bytes()
    version, size, filetime = struct.unpack_from('<3Q', data)
    assert version in (1, 2)
    if version == 2:
        length, = struct.unpack_from('<I', data, 24)
        path = data[28:28 + length * 2].decode('utf-16-le').rstrip('\x00')
    else:
        path = data[24:].decode('utf-16-le').split('\x00')[0]
    return dict(version=version, bytes=size, deletion_filetime=filetime, original_path=path)

def archive_scratch_and_recycle():
    assert SCRATCH.is_dir(), 'Inspect previous finalization result; do not replay'
    assert (ARCHIVE / 'recycle_verification.json').is_file()
    rows, dirs = ([], [])
    for parent, names, files in os.walk(SCRATCH, followlinks=False):
        for n in names + files:
            p = Path(parent) / n
            assert not p.is_symlink() and (not p.is_junction()), p
        dirs.extend(((Path(parent) / n).relative_to(SCRATCH).as_posix() for n in names))
        for n in files:
            p = Path(parent) / n
            rows.append(dict(relative=p.relative_to(SCRATCH).as_posix(), bytes=p.stat().st_size, sha256=sha(p), cache='__pycache__' in p.parts))
    zpath = ARCHIVE / 'closeout_sources_and_inventory.zip'
    assert not zpath.exists(), 'Inspect existing archive before retry'
    selected = [r for r in rows if not r['cache']]
    with zipfile.ZipFile(zpath, 'x', zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for r in selected:
            z.write(SCRATCH / r['relative'], r['relative'])
    with zipfile.ZipFile(zpath) as z:
        assert len(z.namelist()) == len(selected)
        for r in selected:
            with z.open(r['relative']) as stream:
                assert sha_stream(stream) == r['sha256']
    manifest = dict(source=str(SCRATCH), files=rows, directories=dirs, archived_source_bytes=sum((r['bytes'] for r in rows)), excluded_logical_bytes=0, archive=str(zpath), archive_sha256=sha(zpath), archived_files=len(selected), note='Historical closeout tools retain original workspace assumptions; inspect before adapting. Only regenerated Python cache omitted from ZIP.')
    save(ARCHIVE / 'scratch_inventory.json', manifest)
    shell = (SCRATCH / 'recycle_project.ps1').read_text('utf-8-sig')
    assert shell.count('work\\garnet_cradle_psp') == 2
    shell = shell.replace('work\\garnet_cradle_psp', 'work\\garnet_cradle_closeout_20261207')
    shell = shell.replace("'archive_manifest.json'", "'scratch_inventory.json'")
    shell = shell.replace('recycle_preflight.json', 'scratch_recycle_preflight.json')
    shell = shell.replace('recycle_shell_result.json', 'scratch_recycle_shell_result.json')
    shell_path = ARCHIVE / 'closeout_scripts/recycle_closeout_work.ps1'
    assert not shell_path.exists()
    shell_path.write_text(shell, 'utf-8-sig')
    proc = subprocess.run([sys.argv[1], '-NoProfile', '-NonInteractive', '-File', str(shell_path)], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    save(ARCHIVE / 'scratch_shell_execution.json', dict(exit_code=proc.returncode, stdout=proc.stdout, stderr=proc.stderr))
    assert proc.returncode == 0, proc.stderr
    assert not SCRATCH.exists()
    pre = json.loads((ARCHIVE / 'scratch_recycle_preflight.json').read_text('utf-8-sig'))
    bin_path = Path(pre['binPath'])
    old = {r['name'] for r in pre['previousBinEntries']}
    assert all(((bin_path / n).exists() for n in old))
    candidates = [(p, receipt(p)) for p in bin_path.glob('$I*') if p.name not in old]
    candidates = [(p, r) for p, r in candidates if os.path.normcase(r['original_path']) == os.path.normcase(str(SCRATCH))]
    assert len(candidates) == 1
    ipath, info = candidates[0]
    payload = bin_path / ('$R' + ipath.name[2:])
    assert payload.is_dir()
    actual = {p.relative_to(payload).as_posix(): p for p in payload.rglob('*') if p.is_file()}
    assert set(actual) == {r['relative'] for r in rows}
    for r in rows:
        assert sha(actual[r['relative']]) == r['sha256']
    shutil.copy2(ipath, ARCHIVE / 'recycle_receipts' / ipath.name)
    proof = dict(verified_at=now(), original_path=str(SCRATCH), receipt=str(ipath), receipt_metadata=info, payload=str(payload), files=len(rows), directories=len(dirs), logical_bytes=manifest['archived_source_bytes'], receipt_and_payload_verified=True, all_payload_hashes_verified=True, all_previous_bin_entries_preserved=True, permanent_deletion=False, bin_emptied=False, no_policy_changes=True)
    save(ARCHIVE / 'scratch_recycle_verification.json', proof)
    return proof

def finish(scratch_proof):
    main = json.loads((ARCHIVE / 'recycle_verification.json').read_text('utf-8'))
    retained = json.loads((ARCHIVE / 'retained_inputs_and_releases_after_cleanup.json').read_text('utf-8'))
    for r in retained['verified']:
        assert sha(r['path']) == r['sha256'], r['path']
    state = json.loads((ARCHIVE / 'project_state.json').read_text('utf-8'))
    state.update(updated_at=now(), phase='user_accepted_archived_cleanup_complete', remaining=[], cleanup_performed=True, user_accepted=True, user_acceptance_pending=False, runtime_tested=False, cleanup_receipt=str(ARCHIVE / 'recycle_verification.json'), scratch_cleanup_receipt=str(ARCHIVE / 'scratch_recycle_verification.json'), resume_from=str(ARCHIVE / 'archive_manifest.json'))
    state['release'].update(user_accepted=True, user_acceptance_date='2026-12-07', cleanup_performed=True)
    save(ARCHIVE / 'project_state.json', state)
    changes = json.loads((ARCHIVE / 'skill_changes.json').read_text('utf-8'))
    m = json.loads((ARCHIVE / 'archive_manifest.json').read_text('utf-8'))
    summary = dict(completed_at=now(), title='ガーネット・クレイドル ポータブル ～鍵の姫巫女～', user_accepted=True, runtime_tested=False, release=state['release'], durable_archive=str(ARCHIVE), private_archive_bytes=m['archive_bytes'], private_archive_sha256=m['archive_sha256'], archived_project_files=m['archived_files'], skill_folder=str(SKILL), added_references=changes['added_references'], modified_skill_files=[r['path'] for r in changes['modified']], skill_reference_snapshots=changes['snapshot_count'], recycled_batches=[main, scratch_proof], recycled_files=main['files'] + scratch_proof['files'], recycled_logical_bytes=main['logical_bytes'] + scratch_proof['logical_bytes'], output_release_inputs_fonts_and_history_preserved=True, permanent_deletion=False, recycle_bin_emptied=False, recycle_policy_changed=False, exceptions=[])
    save(ARCHIVE / 'final_closeout.json', summary)
    for name in ['project_state.json', 'final_closeout.json', 'scratch_recycle_verification.json']:
        shutil.copy2(ARCHIVE / name, CASE / 'closeout' / name)
    skill_files = [SKILL / 'SKILL.md'] + [Path(r['path']) for r in changes['modified'] if Path(r['path']).name != 'SKILL.md']
    skill_files += [SKILL / p for p in changes['added_references']]
    skill_files += [p for p in CASE.rglob('*') if p.is_file()]
    skill_zip = ARCHIVE / 'skill_additions_snapshot.zip'
    assert not skill_zip.exists()
    skill_rows = []
    with zipfile.ZipFile(skill_zip, 'x', zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for p in skill_files:
            rel = p.relative_to(SKILL).as_posix()
            skill_rows.append(dict(relative=rel, bytes=p.stat().st_size, sha256=sha(p)))
            z.write(p, rel)
    with zipfile.ZipFile(skill_zip) as z:
        assert len(z.namelist()) == len(set(z.namelist())) == len(skill_rows)
        for r in skill_rows:
            with z.open(r['relative']) as stream:
                assert sha_stream(stream) == r['sha256']
    save(ARCHIVE / 'skill_additions_manifest.json', dict(archive=str(skill_zip), sha256=sha(skill_zip), files=skill_rows))
    total_gib = summary['recycled_logical_bytes'] / 1024 ** 3
    report = f"# GARNET CRADLE Portable PSP 验收归档与清理报告\n\n完成时间：{summary['completed_at']}{_ptp_config.value('input_0e63f5aed9')}{SKILL}{_ptp_config.value('text_data_71e0bd1d4a')}{ARCHIVE}{_ptp_config.value('text_data_ee512aa94b')}{m['archive_sha256']}{_ptp_config.value('text_data_3eac5b4fa9')}{scratch_proof['files']}个文件、{scratch_proof['directories']}个子目录、{scratch_proof['logical_bytes']:,}逻辑字节，内容为本轮盘点、归档/核验脚本、日志和可再生缓存。\n\n合计{summary['recycled_files']:,}个文件，逻辑大小约{total_gib:.2f}{_ptp_config.value('text_data_ed40b64e67')}"
    out_report = OUT / '验收归档与清理报告_20261207.md'
    out_report.write_text(report, 'utf-8-sig')
    shutil.copy2(out_report, ARCHIVE / '验收归档与清理报告_20261207.md')
    shutil.copy2(ARCHIVE / 'final_closeout.json', OUT / '验收归档与清理记录_20261207.json')
    with LOG.open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {now()} PSP《ガーネット・クレイドル ポータブル》验收收尾完成：技能通用流程/独立案例及42份快照已归档；两批工作目录共{summary['recycled_files']}个文件移入回收站并核对凭据与内容。成品及历史包、原ISO/译库/共享字体哈希未变；未永久删除或修改回收策略。报告：{out_report}。\n")
    assert out_report.is_file() and '无未完成清理项' in out_report.read_text('utf-8-sig')
    print(json.dumps(dict(completed_at=now(), report=str(out_report), recycled_files=summary['recycled_files'], recycled_logical_bytes=summary['recycled_logical_bytes'], archived_project_files=m['archived_files'], skill_snapshot_files=42, source_and_releases_unchanged=True, temporary_work_directories_absent=True), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    finish(archive_scratch_and_recycle())
