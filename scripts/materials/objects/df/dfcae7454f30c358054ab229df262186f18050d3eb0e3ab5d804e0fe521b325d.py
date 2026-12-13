"""One-title, copy-only archival stage. No deletion or game-directory writes."""
import _ptp_source_config_0ac724754d as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
import shutil
import sys
import zipfile
PROJECT = Path(_ptp_config.value('input_a09dae556c'))
SKILL = Path(_ptp_config.value('input_649bf0ec55'))
CASE = SKILL / 'assets' / 'cases' / 'miyako-pc-20261204'
OUTPUT = Path(_ptp_config.value('input_4bfcc615ef'))
FINAL = OUTPUT / '雅恋～MIYAKO～月詠の夢 PC 简体中文补丁 v1.4.zip'
FINAL_SHA = '7a8c8861e2eb40efb2c619a709ffe96a1ee05a5bf58dddf397319a636632d57e'
SHARED_LOG = Path(_ptp_config.value('input_1e9a8349fa'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    message = f'\n\n## {stamp} — 雅恋 PC 验收后归档清理\n{text}\n'
    for path in (PROJECT / 'PROGRESS.md', SHARED_LOG, CASE / 'closeout' / 'PROGRESS.md'):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(message)

def checked_copy(source, target, entries):
    assert source.is_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    assert not target.exists(), target
    shutil.copyfile(source, target)
    digest = sha(source.read_bytes())
    assert sha(target.read_bytes()) == digest
    entries.append({'source': str(source), 'archive': str(target), 'size': target.stat().st_size, 'sha256': digest})

def main():
    assert sha(FINAL.read_bytes()) == FINAL_SHA
    assert not (CASE / 'archive-index.json').exists(), 'Archive already exists; inspect before changing'
    progress(_ptp_config.value('text_data_d06eb864d9'))
    entries = []
    evidence = CASE / 'evidence'
    evidence.mkdir()
    selected = ['intake.json', 'PROGRESS.md', 'charset.json', 'native-font-palettes.json', 'font-revision-v12-acceptance.json', 'font-revision-v13-acceptance.json', 'font-revision-v14-acceptance.json', 'font_revision_v12_img_report.json', 'font_revision_v12_six_font_preview.json', 'font_baseline_v14_full_report.json', 'font_baseline_v14_preview_report.json', 'font_baseline_v14_release_build.json', 'ui-font-v12-report.json', 'ui-font-v12-gdi-report.json', 'windows-ui-resource-report.json', 'executable-patch-audit.json', 'names-recap-audit.json', 'mes-patch-audit.json', 'mes-instruction-summary.json', 'font_preview_specified_rows.json', 'unreferenced-symbol-fit-report.json', 'soft-wrap-overflow.json', 'font_baseline_v14_packaged_preview.png', 'font_baseline_v14_packaged_punctuation.png', 'original_fonts_ten_glyphs.png']
    for name in selected:
        checked_copy(PROJECT / name, evidence / name, entries)
    for report in OUTPUT.glob('*MIYAKO*验收*.md'):
        checked_copy(report, evidence / 'original-release-reports' / report.name, entries)
    code_files = sorted([p for p in PROJECT.iterdir() if p.is_file() and p.suffix.lower() in ('.py', '.c', '.h')])
    archive = CASE / 'source-snapshots.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in code_files:
            zf.write(path, 'source/' + path.name)
        for name in ('windows-ui-translations.json', 'native-translation-ledger.json', 'recap-translations.json'):
            zf.write(PROJECT / name, 'title-inputs/' + name)
        for path in PROJECT.glob('*.txt'):
            zf.write(path, 'consumer-evidence/' + path.name)
    with zipfile.ZipFile(archive) as zf:
        assert zf.testzip() is None
        member_hashes = [{'member': name, 'size': len(zf.read(name)), 'sha256': sha(zf.read(name))} for name in zf.namelist()]
        for path in code_files:
            assert zf.read('source/' + path.name) == path.read_bytes()
    dump(CASE / 'source-snapshots-index.json', member_hashes)
    entries.append({'archive': str(archive), 'size': archive.stat().st_size, 'sha256': sha(archive.read_bytes()), 'members': len(member_hashes)})
    glyph_archive = CASE / 'glyph-evidence.zip'
    with zipfile.ZipFile(glyph_archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted((PROJECT / 'font_baseline_v14_evidence').glob('*.json')):
            zf.write(path, path.name)
    with zipfile.ZipFile(glyph_archive) as zf:
        assert zf.testzip() is None and len(zf.namelist()) == 6
        glyph_hashes = [{'member': name, 'sha256': sha(zf.read(name)), 'size': len(zf.read(name))} for name in zf.namelist()]
        for item in glyph_hashes:
            assert item['sha256'] == sha((PROJECT / 'font_baseline_v14_evidence' / item['member']).read_bytes())
    dump(CASE / 'glyph-evidence-index.json', glyph_hashes)
    entries.append({'archive': str(glyph_archive), 'size': glyph_archive.stat().st_size, 'sha256': sha(glyph_archive.read_bytes()), 'members': 6})
    fonts = SKILL / 'assets' / 'fonts' / 'miyako-selected'
    for name in ('LXGW975YuanSC-400W.ttf', 'LXGW975Yuan_OFL.txt', 'SourceHanSansSC-Regular.otf', 'SourceHanSans_LICENSE.txt'):
        checked_copy(PROJECT / 'font_candidates' / name, fonts / name, entries)
    sys.path.insert(0, str(PROJECT / 'font_preview_runtime'))
    from fontTools.ttLib import TTFont
    font_meta = []
    for name in ('LXGW975YuanSC-400W.ttf', 'SourceHanSansSC-Regular.otf'):
        file = fonts / name
        f = TTFont(file)
        names = sorted({record.toUnicode() for record in f['name'].names if record.nameID in (1, 2, 4, 5, 6, 11)})
        font_meta.append({'file': name, 'sha256': sha(file.read_bytes()), 'size': file.stat().st_size, 'source_name_table': names, 'acquisition_url': None, 'provenance_note': 'Exact accepted source bytes retained from task; upstream family URL in original license/name metadata is not claimed to be the original download URL.'})
        f.close()
    dump(fonts / 'source-fonts.json', font_meta)
    dump(CASE / 'candidate-font-inventory.json', [{'file': p.name, 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes()), 'retained': p.name in {'LXGW975YuanSC-400W.ttf', 'LXGW975Yuan_OFL.txt', 'SourceHanSansSC-Regular.otf', 'SourceHanSans_LICENSE.txt'}} for p in (PROJECT / 'font_candidates').iterdir() if p.is_file()])
    preview = json.loads((PROJECT / 'font_baseline_v14_preview_report.json').read_text('utf-8'))
    final_report = json.loads((PROJECT / 'font-revision-v14-acceptance.json').read_text('utf-8'))
    fonts_manifest = []
    with zipfile.ZipFile(FINAL) as zf:
        for font in preview['fonts']:
            rel = f"AdvData/GRP/font{font['font']}.img"
            payload = zf.read(rel)
            fonts_manifest.append({'path': rel, 'size': len(payload), 'sha256': sha(payload), 'samples': [{'id': item['character'] + ':' + item['code'], 'offset': item['offset'], 'length': 338, 'sha256': item['sha256']} for item in font['glyphs']]})
    dump(CASE / 'approved-font-samples.json', {'schema_version': 1, 'title_specific': True, 'release_sha256': FINAL_SHA, 'fonts': fonts_manifest})
    releases = []
    for path in sorted(OUTPUT.rglob('*')):
        if path.is_file() and 'MIYAKO' in path.relative_to(OUTPUT).parts[0] and (path.suffix.lower() != '.md'):
            releases.append({'path': str(path), 'size': path.stat().st_size, 'sha256': sha(path.read_bytes())})
    dump(CASE / 'closeout' / 'protected-release-files-before.json', releases)
    intake = json.loads((PROJECT / 'intake.json').read_text('utf-8'))
    dump(CASE / 'case-record.json', {'title': '雅恋～MIYAKO～月詠の夢', 'platform': 'PC-JP native', 'user_accepted': True, 'acceptance_date': '2026-12-04', 'accepted_release': str(FINAL), 'accepted_release_sha256': FINAL_SHA, 'runtime_tested_by_agent': False, 'source_and_translation_input_locations': intake, 'settings_are_title_specific': True, 'font_sources': str(fonts), 'final_static_status': final_report['status'], 'excluded_bulk_artifacts': ['source game files', 'patched game executables', 'native font IMG payloads', 'local installed dependencies', 'full dialogue/matching dump and duplicate SQLite', 'failed/partial font downloads'], 'recovery_note': 'Final native resources remain in the preserved accepted patch; the original game and translation archive remain at their original external paths. The source snapshot is historical, path-bound and not a generic runnable builder.'})
    dump(CASE / 'archive-index.json', {'status': 'COPIED_AND_HASH_VERIFIED', 'entries': entries, 'source_snapshot_members': len(member_hashes), 'glyph_evidence_members': len(glyph_hashes), 'protected_release_files': len(releases)})
    progress(_ptp_config.value('text_data_34010a954a'))
    print(json.dumps({'case': str(CASE), 'archived_entries': len(entries), 'source_snapshot_members': len(member_hashes), 'glyph_ledgers': len(glyph_hashes), 'protected_release_files': len(releases), 'accepted_patch_sha256': FINAL_SHA, 'deletion_performed': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
