"""Record font provenance, preview identities and the explicit approval boundary."""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import zipfile
WORK = Path(__file__).resolve().parent
FONTS = Path(_ptp_config.value('input_3962ea8379'))
PROGRESS = Path(_ptp_config.value('input_6c20900a52'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    approval = json.loads((WORK / 'previews/v4/font_approval_plan.json').read_text('utf-8'))
    verification = json.loads((WORK / 'previews/v4/independent_preview_verification.json').read_text('utf-8'))
    assert verification['status'] == 'PASS'
    assert verification['plan_sha256'] == sha(WORK / 'previews/v4/font_approval_plan.json')
    source = json.loads((WORK / 'source_verification.json').read_text('utf-8'))
    audit = json.loads((WORK / 'translation_audit.json').read_text('utf-8'))
    serif = {item['name']: item for item in json.loads((WORK / 'sourcehan_release_fonts.json').read_text('utf-8'))}
    release = json.loads((WORK / 'chillround_release.json').read_text('utf-8'))
    downloaded = FONTS / 'ChillRoundF_v3.200.zip'
    provenance = {'selected_for': 'Sorayume Switch font preview; user approval pending', 'online_research': ['GitHub repository search for ChillRound', 'official tagged ChillRound v3.200 release', 'Adobe source-han-serif release branch file inventory and LICENSE'], 'files': [], 'licenses': [{'family': 'ChillRoundF', 'path': str(FONTS / 'LICENSE.txt'), 'sha256': sha(FONTS / 'LICENSE.txt')}, {'family': 'SourceHanSerif', 'path': str(FONTS / 'LICENSE-SourceHanSerif.txt'), 'sha256': sha(FONTS / 'LICENSE-SourceHanSerif.txt')}], 'source_raw_host_dns_failure': 'raw.githubusercontent.com DNS resolution failed; Adobe font downloaded by official Git blob API and exact Git blob SHA-1 verified. Bold/SemiBold exact cached official blobs revalidated against live official release metadata.', 'sourcehan_regular_rejected_for_preview': 'Earlier same-sample weight comparison favored Bold over Regular and SemiBold. Only Bold is proposed for FONTMIN; the exact v4 raster and baseline are in the approval plan.', 'licenses_are_family_specific': True}
    for face in approval['faces']:
        p = Path(face['font_path'])
        entry = {'native_face': face['native_face'], 'selected_family': face['replacement_family'], 'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p), 'font_metadata': face['font_metadata'], 'license': 'SIL Open Font License 1.1'}
        if p.name == 'ChillRoundFRegular.otf':
            with zipfile.ZipFile(downloaded) as archive:
                assert p.read_bytes() == archive.read('ChillRoundF_v3.200/ChillRoundFRegular.otf')
            entry.update({'repository': 'https://github.com/Warren2060/ChillRound', 'release': release['tag_name'], 'download_url': release['assets'][0]['browser_download_url'], 'download_archive_sha256': sha(downloaded)})
        else:
            item = serif[p.name]
            data = p.read_bytes()
            blob_hash = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
            assert blob_hash == item['sha']
            entry.update({'repository': 'https://github.com/adobe-fonts/source-han-serif', 'ref': 'release', 'official_font_url': item['download_url'], 'official_git_blob_url': item['git_url'], 'git_blob_sha1': blob_hash, 'download_method': 'exact prior official download reused after live Git blob hash match'})
        provenance['files'].append(entry)
    assert b'SIL OPEN FONT LICENSE' in (FONTS / 'LICENSE.txt').read_bytes().upper()
    assert b'SIL OPEN FONT LICENSE' in (FONTS / 'LICENSE-SourceHanSerif.txt').read_bytes().upper()
    write(FONTS / 'FONT_PROVENANCE.json', provenance)
    previews = []
    for name in ['FONTMARU_原版与中文十字对比.png', 'FONTMIN_原版与中文十字对比.png', '两字体_标点与共同基线附核.png', '两字体_汉字标点混排附核.png']:
        path = WORK / 'previews/v4' / name
        previews.append({'path': str(path), 'sha256': sha(path), 'bytes': path.stat().st_size})
    checkpoint = {'status': 'WAITING_USER_FONT_APPROVAL', 'date': '2026-12-05', 'work_directory': str(WORK), 'actual_source': _ptp_config.value('input_65769ff19c'), 'source_check': source, 'font_provenance': str(FONTS / 'FONT_PROVENANCE.json'), 'font_approval_plan': str(WORK / 'previews/v4/font_approval_plan.json'), 'previews': previews, 'independent_preview_verification': verification, 'font_policy_requires_approval': {'han': 'selected Chinese faces', 'non_han': 'preserve original native glyphs', 'visual_aliases_without_wording_change': approval['visual_aliases']}, 'superseded_drafts': {'v3': 'Sample-only fit missed full-corpus clipping; not eligible for approval or production.'}, 'story_match_counts': audit, 'native_glyph_cpu_lookup_checks': 7336, 'translation_context_review_pending': True, 'native_ui_and_default_names_pending': True, 'requirements': {'no_image_translation': True, 'prefer_user_database': True, 'no_translation_apis': True, 'length_above_15_is_semantic_review_trigger_not_forced_wrap': True, 'soft_wrap_only_after_wording_and_controls_frozen': True, 'preserve_dynamic_name_controls_branches_pages_and_voice_keys': True, 'latest_font_choice_request_overrides_old_fixed_font_note': True}, 'after_approval': ['classify all script/nameplate/native UI consumers and complete translations', 'trace actual per-surface font sizes, halfwidth/fullwidth advances, line pitch, native textbox width and explicit LF behavior', 'freeze translated text and control anchors; prepare semantic soft-break-only plan with exact inverse proof', 'bake full fonts using approved same native sample records; verify all new characters, original symbol retention and explicit alias mapping', 'build versioned Atmosphere patch to requested NS output folder and reopen final package'], 'patch_output_directory': _ptp_config.value('input_fb09af4d54'), 'patch_produced': False, 'runtime_tested': False}
    write(WORK / 'FONT_APPROVAL_CHECKPOINT.json', checkpoint)
    readme = _ptp_config.value('input_91657fe992')
    (WORK / 'README.md').write_text(readme, encoding='utf-8')
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with PROGRESS.open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {stamp}{_ptp_config.value('text_data_6670787ba1')}{WORK / 'FONT_APPROVAL_CHECKPOINT.json'}。\n")
    print(json.dumps({'status': checkpoint['status'], 'previews': previews, 'font_directory': str(FONTS), 'patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
