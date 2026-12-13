"""Versioned manual Atmosphere overlay; no game image, executable, or keys."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import zipfile
from pathlib import Path
from make_font_preview import FONTS
from project_io import WORK, REPORT, progress, save_json, sha, update_state

def main():
    verification = json.loads((WORK / 'analysis/stage_verification.json').read_text(encoding='utf-8'))
    assert verification['passed']
    build = json.loads((WORK / 'analysis/build_audit.json').read_text(encoding='utf-8'))
    font = json.loads((WORK / 'build/font/audit.json').read_text(encoding='utf-8'))
    layout = json.loads((WORK / 'analysis/layout/final_audit.json').read_text(encoding='utf-8'))
    freeze = json.loads((WORK / 'analysis/text_plan/freeze_summary.json').read_text(encoding='utf-8'))
    donor, = (WORK / 'original/donor').glob('*.sqlite')
    manifest = {'name': '今宵、妖しい口づけを ～綺龍・千影・雪之丞編～ 简体中文补丁', 'version': '0.1.0', 'date': '2026-12-07', 'platform': 'Nintendo Switch / Atmosphere', 'application_id': build['title_id'], 'required_update': '1.2.1', 'update_cnmt_version': 262144, 'build_id': '36FCAAB2D55D0714270017998C66969100000000000000000000000000000000', 'dlc_ids': build['addon_title_ids'], 'language_slot': 'Japanese (jaJP)', 'runtime_tested': False, 'deployment': 'manual RomFS overlay', 'resources': build['resources'], 'coverage': {'narrative_bodies': 56164, 'choices': 846, 'scripts': 262, 'dlc_scripts': 12, 'nameplate_classes': 244, 'ui_selectors': 1395, 'image_text': 'excluded by user'}, 'font': {'family': 'Source Han Serif SC', 'weight': 700, 'source_version': '2.003', 'license': 'SIL OFL1.1', 'raster_em': 50, 'baseline': 47, 'supersample': 8, 'outline_pixels': 1.5, 'outline_gray': 128, 'mappings': font['total_mappings'], 'missing_required_glyphs': 0, 'sha256': font['sha256'], 'approved_sample_pixels_metrics_equal': 40, 'font_source_sha256': font['font_source_sha256']}, 'translation_source': {'supplied_database_sha256': sha(donor.read_bytes()), 'preferred_field': 'machineTrans.rengong', 'declared_provenance': 'DeepSeek-V4.1-Flash machine translation, unproofread', 'model_review': 'exact/whitespace source-context structure checks; targeted name, macro, corruption, quote and orthography review; UI/chapter supplements authored by current model', 'external_translation_api_used': False, 'full_human_proofreading_claimed': False}, 'soft_wrap': layout, 'wording_freeze': freeze}
    notes = _ptp_config.value('text_data_db94fdc86c')
    payload = {}
    for r in build['resources']:
        data = (WORK / 'build/stage' / r['path']).read_bytes()
        assert sha(data) == r['sha256']
        payload[r['path']] = data
    payload['安装说明.txt'] = notes.encode('utf-8-sig')
    payload['发布清单.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payload['静态核验.json'] = (json.dumps(verification, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payload['字体许可证/SourceHanSerif_LICENSE.txt'] = (FONTS / 'LICENSE.txt').read_bytes()
    provenance = json.loads((FONTS / '来源核验.json').read_text(encoding='utf-8'))
    public_provenance = {k: provenance[k] for k in ('family', 'version', 'license', 'research_date', 'source', 'official_release_tree')}
    public_provenance['records'] = [{k: r[k] for k in ('sha256', 'official_git_blob', 'publisher_path')} for r in provenance['records']]
    payload['字体许可证/来源核验.json'] = (json.dumps(public_provenance, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payload['SHA256SUMS.txt'] = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(payload.items()))).encode('utf-8')
    output = Path(json.loads((WORK / 'intake/project.json').read_text(encoding='utf-8'))['output_root'])
    output.mkdir(parents=True, exist_ok=True)
    filename = 'Koyoi_Kiryu_Chikage_Yukinojo_NS_简体中文补丁_v0.1.0_20261207.zip'
    destination = output / filename
    if destination.exists():
        raise FileExistsError(f'Refusing to overwrite existing release: {destination}')
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in sorted(payload.items()):
            z.writestr(name, data)
    record = {'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'runtime_tested': False, 'readback_pending': True}
    save_json(WORK / 'analysis/release_candidate.json', record)
    update_state(stage='release_zip_pending_independent_readback', release_candidate=record, patch_produced=True)
    progress(f"正式候选ZIP已写入指定NS目录（{record['bytes']}字节），正在进行压缩包内原生资源的最后独立回读，尚不标记运行验收。")
    print(json.dumps(record, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
