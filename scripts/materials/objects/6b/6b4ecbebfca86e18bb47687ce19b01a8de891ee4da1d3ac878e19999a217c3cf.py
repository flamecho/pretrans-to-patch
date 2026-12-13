"""Archive durable evidence only after every release gate has passed."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter
import shutil
import zipfile
from project import *
from package_release import ARCHIVE, DURABLE
from cpk_stream_repack import file_sha

def main():
    verification = load(WORK / 'release_verification.json')
    native = load(WORK / 'final_native/layout_native_proof.json')
    font_native = load(WORK / 'final_native/font_native_proof.json')
    generic = load(WORK / 'generic_zip_verification.json')
    assert verification['archive_sha256'] == file_sha(ARCHIVE)
    assert native['counts']['pages'] == 47138 and native['full_corpus_native_body']
    assert len(font_native['fonts']) == 3 and generic['status'] == 'PASS'
    assert not load(WORK / 'surface_checks/table_width_failures.json')
    assert not load(WORK / 'surface_checks/widest_name_stress.json')['failures']
    intake = load(WORK / 'intake.json')
    assert file_sha(Path(intake['release'])) == intake['release_sha256']
    assert file_sha(Path(_ptp_config.value('input_82bb925298'))) == '020e01a48bd25c70b291055e0ab502aaa7d445594c2f0574dfddf11586b4a800'
    DURABLE.mkdir(parents=True, exist_ok=True)
    copies = ['intake.json', 'baseline/proof.json', 'baseline_audit/script_identity.json', 'font_diagnosis.json', 'font_repair_proof.json', 'release_verification.json', 'generic_zip_verification.json', 'final_native/font_native_proof.json', 'final_native/layout_native_proof.json', 'candidate_v102/script_proof.json', 'candidate_v102/cpk_proof.json', 'candidate_v102/replacements.json', 'layout/proof.json', 'layout/page_plans.json', 'layout/semantic_audit.json', 'layout/remaining_short_rows.json', 'layout/refined_phrase_breaks.json', 'layout/manual_semantic_review.json', 'layout/shared_field_conflicts.json', 'text/frozen_pages.json', 'text/required_characters.json', 'surface_checks/nameplates.json', 'surface_checks/tables.json', 'surface_checks/mixed_glyphs.json', 'surface_checks/table_width_failures.json', 'surface_checks/widest_name_stress.json', 'font_preview_v2/approval.json', 'font_preview_v2/preview_proof.json', 'native_v101/proof.json', 'previews/digits_before_after.png', 'previews/digits_before_after.json']
    for name in ('advfont', 'advfont2', 'sysfont'):
        copies.extend(('fonts_full/' + name + ext for ext in ('.proof.json', '.failures.json')))
    for name in copies:
        src, dst = (WORK / name, DURABLE / name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        assert file_sha(src) == file_sha(dst)
    for src in WORK.glob('*.py'):
        dst = DURABLE / '本作专属复现资料' / src.name
        dst.parent.mkdir(exist_ok=True)
        shutil.copyfile(src, dst)
    with zipfile.ZipFile(ARCHIVE) as z:
        for name in z.namelist():
            if name.startswith('licenses/') or name in ('安装说明.txt', 'docs/字体来源与授权.json', 'docs/范围说明.md', 'docs/版本继承.json'):
                dst = DURABLE / '随包说明' / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(z.read(name))
    fonts = load(WORK / 'font_repair_proof.json')
    digit_summary = {}
    for name, proof in fonts.items():
        digits = [g for g in proof['changed_glyphs'] if g['char'].isdigit()]
        digit_summary[name] = {'old_digit_ink_heights': [g['old_alpha_bbox'][3] - g['old_alpha_bbox'][1] for g in digits], 'new_digit_ink_heights': [g['new_alpha_bbox'][3] - g['new_alpha_bbox'][1] for g in digits], 'changed_glyphs': proof['changed_count'], 'sha256': proof['sha256']}
    layout_proof = load(WORK / 'layout/proof.json')['counts']
    names = load(WORK / 'surface_checks/nameplates.json')['fixtures']
    screenshot = next((r['wrapped'] for r in load(WORK / 'layout/page_plans.json') if '始终不肯看那婴儿一眼' in r['text']))
    summary = {'status': 'built_and_static_verified_awaiting_user_runtime_acceptance', 'patch_version': '1.0.2', 'archive': str(ARCHIVE), 'sha256': file_sha(ARCHIVE), 'bytes': ARCHIVE.stat().st_size, 'baseline_archive': intake['release'], 'baseline_sha256': intake['release_sha256'], 'title_id': TITLE, 'build_id': BUILD_ID, 'digits': digit_summary, 'layout': layout_proof, 'script_changes': verification['counts'], 'nameplate_cases': len(names), 'wording_changes': 0, 'ips_unchanged': True, 'old_releases_hashes_unchanged': True, 'final_zip': verification, 'native_layout': native, 'runtime_tested': False, 'accepted': False, 'cleanup_performed': False, 'durable_evidence': str(DURABLE), 'workspace_preserved': str(WORK)}
    save(DURABLE / '最终交付记录.json', summary)
    md = f"{_ptp_config.value('text_data_e5f7373575')}{ARCHIVE}`\n- 大小：{ARCHIVE.stat().st_size:,} 字节。\n- SHA-256：`{file_sha(ARCHIVE)}`。\n- 适用游戏日版v1.0.0（内部版本0），Title ID `{TITLE}`，Build ID `{BUILD_ID}`。\n- 修改基线为实际发行v1.0.1 ZIP，SHA-256 `{intake['release_sha256']}{_ptp_config.value('text_data_daefadab4c')}{layout_proof['soft_breaks']:,}处显式软换行。单行{layout_proof['rows_1']:,}、两行{layout_proof['rows_2']:,}、三行{layout_proof['rows_3']:,}、四行{layout_proof['rows_4']:,}{_ptp_config.value('text_data_0f7f4646d6')}{screenshot}{_ptp_config.value('text_data_7927eb2e97')}{verification['counts']['changed_scripts']}份脚本的{verification['counts']['changed_fields']:,}{_ptp_config.value('text_data_20884b3caa')}{native['counts']['additional_surface_cases']:,}组回看/全屏，{native['counts'].get('default_name_cases', 0):,}组默认姓名，以及最长自定义姓名、Scale控制与四行高度检查通过。\n- {len(names)}{_ptp_config.value('text_data_3c952992cd')}"
    (DURABLE / '制作与验证报告.md').write_text(md, encoding='utf-8')
    ARCHIVE.with_suffix('.sha256').write_text(file_sha(ARCHIVE) + '  ' + ARCHIVE.name + '\n', encoding='utf-8')
    save(DURABLE / '归档文件校验.json', {p.relative_to(DURABLE).as_posix(): file_sha(p) for p in DURABLE.rglob('*') if p.is_file() and p.name != '归档文件校验.json'})
    save(WORK / 'completed.json', summary)
    progress(f'v1.0.2数字字库/语义软换行修正完成，最终ZIP及全量原生CPU回读通过；{ARCHIVE.stat().st_size:,}字节，报告已归档。未启动游戏，待用户画面验收；旧成品和工作资料保留。')
    print(ARCHIVE)
    print(file_sha(ARCHIVE))
    print(DURABLE)
if __name__ == '__main__':
    main()
