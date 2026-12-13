"""Save current input/font preview evidence and record the explicit review gate."""
import _ptp_source_config_a7e7690570 as _ptp_config
from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib
import json
import shutil
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_7420393c10'))
SHARED = Path(_ptp_config.value('input_c9cc323538'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    preview = WORK / 'font_preview'
    manifest = json.loads((preview / 'preview_manifest.json').read_text(encoding='utf-8'))
    sans = json.loads((SHARED / 'source-han-sans/来源与校验.json').read_text(encoding='utf-8-sig'))
    serif = json.loads((SHARED / 'source-han-serif/Hoshioji_Seigan_来源核验_20261207.json').read_text(encoding='utf-8-sig'))
    chill_source = SHARED / 'BeastsPrincesses_candidates_20261205/来源与授权.json'
    chill = json.loads(chill_source.read_text(encoding='utf-8-sig'))
    provenance = []
    for face in manifest['faces']:
        font = SHARED / face['candidate']
        if 'source-han-sans/' in face['candidate']:
            source = next((row for row in sans['files'] if row['path'] == str(font)))
            assert sha(font) == source['sha256']
            expected_blob = source['git_blob_computed']
            upstream = source['url']
            record_path = SHARED / 'source-han-sans/来源与校验.json'
        elif 'source-han-serif/' in face['candidate']:
            source = next((row for row in serif['records'] if row['path'] == str(font)))
            assert sha(font) == source['sha256']
            expected_blob = source['expected_git_blob']
            upstream = source['source_url']
            record_path = SHARED / 'source-han-serif/Hoshioji_Seigan_来源核验_20261207.json'
        else:
            source = next((row for row in chill['fonts'] if row['file'] == str(font)))
            assert sha(font) == source['sha256']
            expected_blob = None
            upstream = source['source_url']
            record_path = chill_source
        data = font.read_bytes()
        blob = hashlib.sha1(f'blob {len(data)}\x00'.encode() + data).hexdigest()
        if expected_blob:
            assert blob == expected_blob
        license_path = font.parent / 'LICENSE.txt'
        assert license_path.is_file()
        provenance.append({'file': str(font), 'label': face['label'], 'sha256': sha(font), 'git_blob': blob, 'previous_record_blob_matches': blob == expected_blob if expected_blob else None, 'previous_provenance_record': str(record_path), 'previous_record_sha256': sha(record_path), 'upstream_source': upstream, 'license': 'SIL Open Font License 1.1', 'license_file': str(license_path), 'license_sha256': sha(license_path), 'official_network_retrieval_succeeded_this_task': False, 'cache_reused_and_locally_rehashed': True})
    provenance_path = SHARED / 'Alice_Toybox_PSP_candidates_20261208'
    provenance_path.mkdir(exist_ok=True)
    (provenance_path / '来源与本次校验.json').write_text(json.dumps({'updated_at': now, 'fonts': provenance, 'note': '本次官方源查询与直连均失败；沿用已有官方来源记录的共享缓存并重新验证字节。没有声称本次重新在线下载或核验。'}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for face in manifest['faces']:
        license_path = (SHARED / face['candidate']).parent / 'LICENSE.txt'
        shutil.copy2(license_path, provenance_path / (Path(face['candidate']).parent.name + '_LICENSE.txt'))
    evidence = REPORT / '字体预览'
    evidence.mkdir(exist_ok=True)
    for name in ('字体对比_四套原生PGF.png', '标点数字_原生PGF.png', 'preview_manifest.json', 'original_codec_validation.json', 'original_font_metrics.json'):
        shutil.copy2(preview / name, evidence / name)
        assert sha(preview / name) == sha(evidence / name)
    shutil.copy2(provenance_path / '来源与本次校验.json', evidence / '字体来源与校验.json')
    input_iso = Path(_ptp_config.value('input_6c574e361a'))
    donor = Path(_ptp_config.value('input_1ce4cda066'))
    inputs = {'updated_at': now, 'iso': str(input_iso), 'iso_size': input_iso.stat().st_size, 'iso_sha256_previously_verified': 'a2bff75b20a6b926b22e42bef44fc7436137d125b63fff9be22b50d89a773020', 'param_sfo': json.loads((WORK / 'param_sfo.json').read_text(encoding='utf-8')), 'donor_archive': str(donor), 'donor_archive_sha256': sha(donor), 'donor_actual_rows': 51545, 'donor_notice': 'DeepSeek-V4.1-Flash unproofread machine translations', 'scenario_files': 228, 'scenario_display_candidates': 59053, 'name_macro_review_candidates': 1400, 'translation_api_called': False, 'font_preview_approved': False, 'patch_production_started': False, 'runtime_tested': False, 'pending': ['font preview approval', 'system/UI coverage and context review', 'ordered name macro restoration', 'native wrapping/geometry', 'complete glyph bake', 'CPK rebuild', 'PSP template tool and package readback']}
    (REPORT / '输入与阶段证据.json').write_text(json.dumps(inputs, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text(encoding='utf-8-sig'))
    state.update(updated_at=now, phase='font_preview_ready_waiting_user', font_preview_approved=False, patch_production_started=False, preview=str(evidence / '字体对比_四套原生PGF.png'), source_disc_id='ULJM05995', checked_candidate_characters=3285, candidate_coverage_missing=0, full_game_coverage_final=False)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    line = f"\n- {now} 《おもちゃ箱の国のアリス》PSP：四套字体PGF小样已写入并独立回读，十字预览与标点数字图保存至{evidence}{_ptp_config.value('text_data_14ae0b14f8')}"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_a5c5365482'))):
        with path.open('a', encoding='utf-8') as handle:
            handle.write(line)
    print('Durable preview evidence:', evidence)
    print('Source-font provenance:', provenance_path)
    print('Phase:', state['phase'])
if __name__ == '__main__':
    main()
