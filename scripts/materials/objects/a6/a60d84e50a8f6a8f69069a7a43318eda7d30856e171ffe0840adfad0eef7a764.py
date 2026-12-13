"""User revision: deepen faces 1/3 and use a round face for font 4."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import shutil
import zipfile
import build_font_preview as preview_builder
from pgf_verify_independent import IndependentPGF
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_988493796a'))
SHARED = preview_builder.SHARED
NEW_PREVIEW = WORK / 'font_preview_v2'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_chill_bold():
    record = SHARED / 'TYB_MAIN_ChillRound_official_20261204/FONT_PROVENANCE_v3.200.json'
    data = json.loads(record.read_text(encoding='utf-8-sig'))
    archive = Path(data['archive_path'])
    assert sha(archive) == data['archive_sha256']
    member = next((row for row in data['members'] if row['member'].endswith('/ChillRoundFBold.otf') and (not row['member'].startswith('__MACOSX/'))))
    source = SHARED / 'chill-round-v3.200/ChillRoundFBold.otf'
    with zipfile.ZipFile(archive) as zipped:
        zipped_bytes = zipped.read(member['member'])
    assert source.read_bytes() == zipped_bytes
    assert sha(source) == member['sha256']
    return {'font': str(source), 'sha256': sha(source), 'cached_official_archive': str(archive), 'archive_sha256': sha(archive), 'archive_member': member['member'], 'byte_equal_to_retained_official_release': True, 'previous_record': str(record), 'previous_record_sha256': sha(record), 'source_url': data['release_download'], 'license': 'SIL Open Font License 1.1', 'network_retrieval_this_revision': False}

def main():
    assert not NEW_PREVIEW.exists(), 'Use a fresh revision directory instead of overwriting a previous preview'
    old_manifest_path = WORK / 'font_preview/preview_manifest.json'
    old = json.loads(old_manifest_path.read_text(encoding='utf-8'))
    bold_provenance = verify_chill_bold()
    preview_builder.OUT = NEW_PREVIEW
    preview_builder.FACES = [{'id': '1', 'original': 'FOTTsukuMinPr5ND.PGF', 'style': '明朝／宋体', 'candidate': 'source-han-serif/SourceHanSerifSC-Regular.otf', 'label': '思源宋体 Regular · 加深', 'y_shift': 0, 'coverage_gamma': 0.72}, {'id': '2', 'original': 'FOTTsukuGoProB.PGF', 'style': '黑体', 'candidate': 'source-han-sans/SourceHanSansSC-Medium.otf', 'label': '思源黑体 Medium', 'y_shift': 0, 'coverage_gamma': 1.0}, {'id': '3', 'original': 'FOTTsukuBRdGothicStdB.PGF', 'style': '圆体', 'candidate': 'chill-round-v3.200/ChillRoundFRegular.otf', 'label': '寒蝉全圆体 Regular · 加深', 'y_shift': -1, 'coverage_gamma': 0.72}, {'id': '4', 'original': 'FOTSlumpStdDB.PGF', 'style': 'POP → 粗圆体', 'candidate': 'chill-round-v3.200/ChillRoundFBold.otf', 'label': '寒蝉全圆体 Bold', 'y_shift': -1, 'coverage_gamma': 1.0}]
    preview_builder.main(revision_label='调整版 v2')
    manifest_path = NEW_PREVIEW / 'preview_manifest.json'
    current = json.loads(manifest_path.read_text(encoding='utf-8'))
    delta_checks = []
    for before, after in zip(old['faces'], current['faces']):
        assert before['id'] == after['id']
        original_font, revised_font = (IndependentPGF(before['sample_font']), IndependentPGF(after['sample_font']))
        evidence = {'face': after['id'], 'native_readback_verified': True}
        if after['id'] == '2':
            assert sha(Path(before['sample_font'])) == sha(Path(after['sample_font']))
            evidence['entire_sample_font_byte_identical_to_v1'] = True
        elif after['id'] in ('1', '3'):
            old_ink, new_ink, pixels_checked = (0, 0, 0)
            for row in after['sample_records']:
                a, b = (original_font.glyph(row['char']), revised_font.glyph(row['char']))
                for key in ('width', 'height', 'left', 'top', 'dimension', 'xadj', 'yadj', 'advance'):
                    assert a[key] == b[key], (after['id'], row['char'], key)
                aa, bb = (a['image'].tobytes(), b['image'].tobytes())
                assert all((new >= prev for prev, new in zip(aa, bb)))
                assert all(((prev == 0) == (new == 0) for prev, new in zip(aa, bb)))
                old_ink += sum(aa)
                new_ink += sum(bb)
                pixels_checked += len(aa)
            assert new_ink > old_ink
            evidence.update(geometry_and_advance_unchanged=True, transparent_support_unchanged=True, all_pixels_same_or_darker=True, sample_pixels_checked=pixels_checked, integrated_coverage_ratio=new_ink / old_ink)
        else:
            assert Path(after['candidate']).name == 'ChillRoundFBold.otf'
            assert after['candidate_source_sha256'] == bold_provenance['sha256']
            evidence.update(round_font_source_verified=True, missing_source_characters=after['missing_translation_characters'])
        delta_checks.append(evidence)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    current.update(user_request='1 3加深 4用圆体', baseline_manifest=str(old_manifest_path), baseline_manifest_sha256=sha(old_manifest_path), revision_checks=delta_checks, bold_round_provenance=bold_provenance)
    manifest_path.write_text(json.dumps(current, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    durable = REPORT / '字体预览_v2'
    durable.mkdir(exist_ok=False)
    for name in ('字体对比_四套原生PGF.png', '标点数字_原生PGF.png', 'preview_manifest.json'):
        shutil.copy2(NEW_PREVIEW / name, durable / name)
        assert sha(NEW_PREVIEW / name) == sha(durable / name)
    shared_report = SHARED / 'Alice_Toybox_PSP_candidates_20261208/圆体Bold来源与校验_v2.json'
    assert not shared_report.exists()
    shared_report.write_text(json.dumps({'updated_at': now, **bold_provenance}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text(encoding='utf-8-sig'))
    state.update(updated_at=now, phase='font_preview_v2_ready_waiting_user', font_preview_approved=False, preview_revision='v2', preview=str(durable / '字体对比_四套原生PGF.png'), user_font_revision_request='1 3加深 4用圆体', patch_production_started=False)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    entry = f"\n- {now}{_ptp_config.value('text_data_330be73a78')}{durable}。字体待用户确认，未制作正式补丁，runtime_tested:false。\n"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_0eec95668c'))):
        with path.open('a', encoding='utf-8') as handle:
            handle.write(entry)
    print(json.dumps(delta_checks, ensure_ascii=False, indent=2))
    print('Durable preview:', durable)
if __name__ == '__main__':
    main()
