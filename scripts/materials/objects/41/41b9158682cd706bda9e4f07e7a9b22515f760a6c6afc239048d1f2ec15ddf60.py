"""Versioned Miyabi-volume Atmosphere release and immutable closeout records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import argparse
import datetime
import json
import shutil
import zipfile
from pathlib import Path
from project_io import REPORT, WORK, progress, save_json, sha, update_state
VERSION = '0.1.0'
ROOT = WORK / 'analysis'
STAGE = WORK / 'build/stage'

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def package():
    state = read(WORK / 'intake/project.json')
    build = read(ROOT / 'build_audit.json')
    verification = read(ROOT / 'stage_verification.json')
    behavior = read(ROOT / 'nameentry_behavior/stage_behavior_checks.json')
    font = read(WORK / 'build/font/audit.json')
    wraps = read(ROOT / 'layout/final_audit.json')
    freeze = read(ROOT / 'text_plan/freeze_summary.json')
    identity = read(ROOT / 'resource_inventory.json')
    donor = read(ROOT / 'donor_identity.json')
    assert verification['passed'] and behavior['passed'] and font['passed']
    assert len(build['resources']) == 31 and len(build['scripts']) == 261 and (build['translated_rows'] == 57490)
    assert behavior['added_han_checked'] == 1281 and behavior['ascii_letter_digit_tests_both_fields'] == 124
    day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d')
    path = Path(state['output_root']) / f'Koyoi_Miyabi_Kyoga_Samon_NS_简体中文补丁_v{VERSION}_{day}.zip'
    partial = path.with_suffix('.zip.partial')
    assert not path.exists() and (not partial.exists())
    main = next((r for r in identity['effective_exefs'] if r['name'] == 'main'))
    manifest = {'name': state['title'] + ' 简体中文补丁', 'version': VERSION, 'created_at': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds'), 'platform': 'Nintendo Switch / Atmosphere', 'application_id': '0100C2000E08C000', 'required_update': '1.2.1', 'update_cnmt_version': 262144, 'build_id': main['build_id'], 'dlc_ids': build['addon_title_ids'], 'language_slot': 'Japanese (jaJP)', 'deployment': 'manual RomFS overlay', 'resources': build['resources'], 'coverage': {'narrative_bodies': 56637, 'choices': 853, 'scripts': 261, 'base_scripts': 250, 'dlc_scripts': 11, 'nameplate_classes': 260, 'ui_selectors': 1395, 'image_text': 'excluded'}, 'font': {'family': 'Source Han Serif SC', 'weight': 700, 'source_version': '2.003', 'license': 'SIL OFL1.1', 'approved_appearance': 'Same B horizontal-stroke weight as Kiryu v0.1.5', 'raster_em': 50, 'baseline': 47, 'supersample': 8, 'vertical_radius_samples': 5, 'horizontal_radius_samples': 0, 'nominal_horizontal_stroke_gain_px': 1.25, 'outline_pixels': 1.5, 'outline_gray': 128, 'mappings': 8394, 'required_characters': verification['required_characters'], 'missing_glyphs': [], 'sha256': font['sha256'], 'source_sha256': font['font_source_sha256'], 'existing_approved_B_glyphs_exact': 8288, 'additional_title_required_glyphs': 106, 'approved_sample_pixels_and_metrics_equal': 51}, 'translation_source': {'supplied_archive_sha256': donor['sha256'], 'preferred_field': 'machineTrans.rengong', 'declared_provenance': 'DeepSeek-V4.1-Flash unproofread machine translation', 'exact_matches': 57486, 'whitespace_normalized_matches': 4, 'model_review': 'targeted name/macro/subject/quote/orthography and UI supplementation', 'full_human_proofreading_claimed': False, 'external_translation_api_used': False}, 'wording_freeze': freeze, 'soft_wrap': wraps, 'nameentry': {'font_supported_printable_characters': True, 'unsupported_hash_and_controls_retain_original_check': True, 'keyboard_limit_each_field': 5, 'actual_native_backed_Lua_checks': '姓名输入行为核验.json', 'fixture_services_lifetime_and_forced_gc_explicit': True}, 'native_integrity': {'BEA_directory_and_payload_stream_order_checked': True, 'BNTX_alignment_checked': True, 'FLYT_text_capacity_and_length_checked': True, 'voice_branch_and_non_display_operands_preserved': True}, 'runtime_tested': False, 'runtime_status': 'awaiting_user_gameplay_and_font_acceptance'}
    notes = f"{state['title']}\nNintendo Switch 简体中文补丁 v{VERSION}{_ptp_config.value('text_data_b7f6f70d7b')}"
    payload = {r['path']: (STAGE / r['path']).read_bytes() for r in build['resources']}
    for row in build['resources']:
        assert sha(payload[row['path']]) == row['sha256'] and len(payload[row['path']]) == row['bytes']
    for name, value in (('发布清单.json', manifest), ('静态核验.json', verification), ('姓名输入行为核验.json', behavior), ('B字库核验.json', font), ('软换行核验.json', wraps)):
        payload[name] = encoded(value)
    payload['安装说明.txt'] = notes.encode('utf-8-sig')
    payload['字体许可证/SourceHanSerif_LICENSE.txt'] = (Path(font['source_face']).parent / 'LICENSE.txt').read_bytes()
    for name in ('LICENSE', '说明.txt'):
        payload['译库来源/' + name] = (WORK / 'original/donor' / name).read_bytes()
    payload['SHA256SUMS.txt'] = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(payload.items()))).encode('utf-8')
    with zipfile.ZipFile(partial, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(partial) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist())) == len(payload)
        for name, data in payload.items():
            assert archive.read(name) == data
    partial.rename(path)
    record = {'version': VERSION, 'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes()), 'zip_members': len(payload), 'runtime_resources': 31, 'font_sha256': font['sha256'], 'readback_pending': True, 'static_verified': False, 'runtime_tested': False, 'accepted_by_user': False}
    save_json(ROOT / 'release_candidate.json', record)
    update_state(stage='packaged_pending_final_zip_readback', release_candidate=record, pending=['Final ZIP resource/name/font readback', 'Eden installation', 'User runtime acceptance'])
    progress(f'本篇正式候选ZIP已生成：{len(payload)}成员、31资源，准备从实际压缩包回读字体/文本/姓名流程；未将另一篇资源或TitleID混入。')
    print(json.dumps(record, ensure_ascii=False, indent=2))

def finalize():
    release = read(ROOT / 'release_candidate.json')
    verification = read(ROOT / 'release_readback.json')
    behavior = read(ROOT / 'nameentry_behavior/release_behavior_checks.json')
    visual = read(ROOT / 'release_visual.json')
    assert verification['passed'] and verification['all_zip_members_hash_verified'] and behavior['passed']
    assert verification['zip'] == behavior['from_zip'] == visual['zip'] == release['path']
    path = Path(release['path'])
    assert sha(path.read_bytes()) == release['sha256']
    with zipfile.ZipFile(path) as archive:
        assert len(archive.namelist()) == release['zip_members']
        instructions = archive.read('安装说明.txt')
    notes = path.with_name(path.stem + '_安装说明.txt')
    checksum = path.with_suffix('.zip.sha256')
    for target, data in ((notes, instructions), (checksum, f"{release['sha256']}  {path.name}\n".encode('utf-8'))):
        assert not target.exists()
        with target.open('xb') as handle:
            handle.write(data)
    release.update(readback_pending=False, static_verified=True, instructions=str(notes), checksum_file=str(checksum), runtime_status='awaiting_user_gameplay_and_font_acceptance')
    save_json(ROOT / 'release_final.json', release)
    save_json(REPORT / '正式发布.json', release)
    evidence = REPORT / '发布核验证据'
    evidence.mkdir(exist_ok=True)
    for relative in ('resource_inventory.json', 'package_identity.json', 'donor_identity.json', 'sibling_reuse_evidence.json', 'build_audit.json', 'stage_verification.json', 'release_readback.json', 'release_visual.json', 'layout/final_audit.json', 'layout/manual_phrase_review.json', 'text_plan/freeze_summary.json', 'text_plan/wording_corrections.json', 'text_plan/reviewed_names.json', 'ui_plan/plan.json', 'nameentry_behavior/release_behavior_checks.json', 'nameentry_behavior/fixture_lifetime_diagnostics.json'):
        target = evidence / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)
        assert target.read_bytes() == (ROOT / relative).read_bytes()
    report = f"# 雅・京牙・沙門編：补译、B字库与软换行\n\n成品：`{path}`  \n大小：{release['bytes']:,}字节；SHA-256：`{release['sha256']}{_ptp_config.value('text_data_4b8f28b3a6')}"
    (REPORT / '发布报告.md').write_text(report, encoding='utf-8')
    update_state(stage='release_verified_pending_install', release=release, release_candidate=release, patch_produced=True, static_verified=True, runtime_tested=False, narrative_extracted_rows=57490, included_scripts=261, ui_selectors=1395, pending=['Eden installation', 'User runtime acceptance'])
    progress(f"本篇正式ZIP独立回读通过：31资源/57490记录、B字体与姓名流程验证通过；SHA256 {release['sha256']}。正在完成Eden安装与持久报告，运行效果待用户复测。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args()
    finalize() if args.finalize else package()
