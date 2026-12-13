"""Complete durable references and prove all retained assets before recycling."""
import _ptp_source_config_0ac724754d as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import ast
import argparse
import hashlib
import json
import re
import shutil
import zipfile
SKILL = Path(_ptp_config.value('input_aaa5e97e7f'))
CASE = SKILL / 'assets' / 'cases' / 'miyako-pc-20261204'
PROJECT = Path(_ptp_config.value('input_7931a46609'))
OUTPUT = Path(_ptp_config.value('input_01c8496004'))
LOG = Path(_ptp_config.value('input_017fe04151'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume-verified', action='store_true', help='Resume only after inspecting partial outputs')
    args = parser.parse_args()
    index = json.loads((CASE / 'archive-index.json').read_text('utf-8'))
    assert not (CASE / 'archive-integrity.json').exists()
    for name in ('font_revision_v13_packaged_preview.png', 'font_revision_v12_six_font_preview.png'):
        source, target = (PROJECT / name, CASE / 'evidence' / name)
        if target.exists():
            assert args.resume_verified and sha(source.read_bytes()) == sha(target.read_bytes())
        else:
            shutil.copyfile(source, target)
        assert sha(source.read_bytes()) == sha(target.read_bytes())
        if not any((item['archive'] == str(target) for item in index['entries'])):
            index['entries'].append({'source': str(source), 'archive': str(target), 'size': target.stat().st_size, 'sha256': sha(target.read_bytes())})
    notices = sorted((p for p in (PROJECT / 'font_candidates').iterdir() if p.is_file() and ('LICENSE' in p.name.upper() or 'README' in p.name.upper() or 'OFL' in p.name.upper())))
    notice_zip = CASE / 'candidate-font-notices.zip'
    if notice_zip.exists():
        assert args.resume_verified
    else:
        with zipfile.ZipFile(notice_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for path in notices:
                zf.write(path, path.name)
    with zipfile.ZipFile(notice_zip) as zf:
        assert zf.testzip() is None
        for path in notices:
            assert zf.read(path.name) == path.read_bytes()
    if not any((item['archive'] == str(notice_zip) for item in index['entries'])):
        index['entries'].append({'archive': str(notice_zip), 'size': notice_zip.stat().st_size, 'sha256': sha(notice_zip.read_bytes()), 'members': len(notices)})
    dump(CASE / 'archive-index.json', index)
    for item in index['entries']:
        assert sha(Path(item['archive']).read_bytes()) == item['sha256'], item['archive']
    for zip_name, index_name in (('source-snapshots.zip', 'source-snapshots-index.json'), ('glyph-evidence.zip', 'glyph-evidence-index.json')):
        with zipfile.ZipFile(CASE / zip_name) as zf:
            assert zf.testzip() is None
            for item in json.loads((CASE / index_name).read_text('utf-8')):
                assert sha(zf.read(item['member'])) == item['sha256']
    final_report = json.loads((CASE / 'evidence' / 'font-revision-v14-acceptance.json').read_text('utf-8'))
    for key, name in (('packaged_readback_preview', 'font_baseline_v14_packaged_preview.png'), ('packaged_punctuation_detail', 'font_baseline_v14_packaged_punctuation.png')):
        final_report[key] = str(CASE / 'evidence' / name)
    final_report['font_evidence_path'] = str(CASE / 'glyph-evidence.zip')
    historical_test = final_report['manual_overlay_test'].pop('path')
    final_report['manual_overlay_test'].update(historical_path=historical_test, evidence_disposition='Disposable isolated test tree; see closeout/cleanup-receipt.json for its OS-recycle disposition')
    final_report['user_acceptance'] = {'accepted': True, 'date': '2026-12-04', 'agent_runtime_status_unchanged': True}
    dump(CASE / 'accepted-release.json', final_report)
    replacements = {str(PROJECT / 'font_baseline_v14_packaged_preview.png'): str(CASE / 'evidence' / 'font_baseline_v14_packaged_preview.png'), str(PROJECT / 'font_baseline_v14_packaged_punctuation.png'): str(CASE / 'evidence' / 'font_baseline_v14_packaged_punctuation.png'), str(PROJECT / 'font-revision-v14-acceptance.json'): str(CASE / 'accepted-release.json'), str(PROJECT / 'font_baseline_v14_evidence'): str(CASE / 'glyph-evidence.zip'), str(PROJECT / 'font_revision_v13_packaged_preview.png'): str(CASE / 'evidence' / 'font_revision_v13_packaged_preview.png'), str(PROJECT / 'font-revision-v13-acceptance.json'): str(CASE / 'evidence' / 'font-revision-v13-acceptance.json')}
    repaired = []
    for path in OUTPUT.glob('*MIYAKO*验收*.md'):
        saved = CASE / 'evidence' / 'original-release-reports' / path.name
        old = saved.read_text('utf-8')
        new = old
        for before, after in replacements.items():
            new = new.replace(before, after)
        if new != old:
            current = path.read_text('utf-8')
            assert current in (old, new), ('concurrent-report-edit', path)
            if current != new:
                path.write_text(new, encoding='utf-8')
            assert path.read_text('utf-8') == new
            repaired.append({'path': str(path), 'before_sha256': sha(old.encode('utf-8')), 'after_sha256': sha(path.read_bytes())})
    protected = json.loads((CASE / 'closeout' / 'protected-release-files-before.json').read_text('utf-8'))
    for item in protected:
        assert Path(item['path']).stat().st_size == item['size']
        assert sha(Path(item['path']).read_bytes()) == item['sha256'], item['path']
    intake = json.loads((PROJECT / 'intake.json').read_text('utf-8'))
    source = Path(intake['source'])
    inputs = [Path(intake['database_archive']), source / 'MIYAKO_TSUKIYOMI.exe', *(source / 'AdvData' / 'GRP' / f'font{n}.img' for n in range(6))]
    input_records = []
    for path in inputs:
        if path.is_file():
            input_records.append({'path': str(path), 'size': path.stat().st_size, 'sha256': sha(path.read_bytes()), 'status': 'present_read_only'})
        else:
            input_records.append({'path': str(path), 'status': 'not_at_historical_path', 'action': 'not_searched_or_restored'})
    dump(CASE / 'closeout' / 'protected-input-files-before.json', input_records)
    docs = [SKILL / 'SKILL.md', SKILL / 'references' / 'native-bitmap-baseline-regressions.md', SKILL / 'references' / 'cases' / 'miyako-pc-baseline-20261204.md', SKILL / 'references' / 'font-replacement-workflow.md', SKILL / 'references' / 'reusable-assets.md', SKILL / 'references' / 'validation-and-lessons.md']
    checked_links = 0
    for path in docs:
        for dest in re.findall('\\]\\(([^)]+)\\)', path.read_text('utf-8')):
            if '://' in dest or dest.startswith('#'):
                continue
            target = (path.parent / dest.split('#')[0]).resolve()
            assert target.exists(), (path, dest)
            checked_links += 1
    for path in (SKILL / 'scripts' / 'verify_font_samples.py', SKILL / 'scripts' / 'test_verify_font_samples.py'):
        ast.parse(path.read_text('utf-8'))
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    progress = f"\n\n## {stamp}{_ptp_config.value('text_data_45ea53202b')}{checked_links}条技能文档本地链接，更新了{len(repaired)}份ZIP外验收报告的失效资料路径。所有{len(protected)}个成品文件的字节未变，准备仅将本作临时工作目录移入回收站。\n"
    for path in (PROJECT / 'PROGRESS.md', CASE / 'closeout' / 'PROGRESS.md', LOG):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(progress)
    shutil.copyfile(PROJECT / 'PROGRESS.md', CASE / 'evidence' / 'PROGRESS-final-before-recycle.md')
    preserved = []
    for parent in (CASE, SKILL / 'assets' / 'fonts' / 'miyako-selected'):
        for path in sorted(parent.rglob('*')):
            if path.is_file() and 'closeout' not in path.relative_to(parent).parts and (path.name != 'archive-integrity.json'):
                preserved.append({'path': str(path), 'size': path.stat().st_size, 'sha256': sha(path.read_bytes())})
    for path in docs + [SKILL / 'scripts' / 'verify_font_samples.py', SKILL / 'scripts' / 'test_verify_font_samples.py']:
        preserved.append({'path': str(path), 'size': path.stat().st_size, 'sha256': sha(path.read_bytes())})
    dump(CASE / 'archive-integrity.json', {'status': 'VERIFIED_BEFORE_RECYCLE', 'preserved_files': preserved, 'local_links_checked': checked_links, 'outside_zip_report_links_repaired': repaired, 'protected_release_files': len(protected)})
    print(json.dumps({'status': 'ARCHIVE_AND_LINKS_VERIFIED', 'preserved_files': len(preserved), 'links_checked': checked_links, 'release_files_unchanged': len(protected), 'outside_zip_notes_relinked': len(repaired), 'candidate_notice_members': len(notices), 'ready_for_scoped_recycle': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
