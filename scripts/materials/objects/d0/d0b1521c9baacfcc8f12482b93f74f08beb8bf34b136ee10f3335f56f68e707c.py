"""Preserve final evidence and write a concise, honest release record."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter
import shutil
import zipfile
from project import *
from package_release import ARCHIVE, DURABLE
from cpk_stream_repack import file_sha

def main():
    report = load(WORK / 'release_verification.json')
    native = load(WORK / 'final_native/layout_native_proof.json')
    assert report['archive_sha256'] == file_sha(ARCHIVE)
    assert native['counts']['pages'] == 47138 and native['full_corpus_native_body']
    assert load(WORK / 'generic_zip_verification.json')['status'] == 'PASS'
    font = load(WORK / 'final_native/font_native_proof.json')
    assert len(font['fonts']) == 3
    DURABLE.mkdir(parents=True, exist_ok=True)
    copies = ['intake.json', 'source_verification.json', 'translation_audit.json', 'release_verification.json', 'generic_zip_verification.json', 'native_v101/proof.json', 'final_native/font_native_proof.json', 'final_native/layout_native_proof.json', 'candidate/native_verification/nameplate_proof.json', 'candidate_v2/script_proof.json', 'candidate_v2/table_proof.json', 'candidate_v2/cpk_proof.json', 'layout/proof.json', 'layout/page_plans.json', 'layout/semantic_audit.json', 'layout/remaining_short_rows.json', 'layout/table_layout_proof.json', 'layout/shared_field_conflicts.json', 'text/frozen_pages.json', 'text/required_characters.json', 'text/supplements.json', 'text/table_edits_final.json', 'baseline_audit/proof.json', 'baseline_audit/script_identity.json', 'font_preview_v2/approval.json', 'font_preview_v2/preview_proof.json', 'font_preview_v2/字体十字对照_v2.png', 'baseline/translation_provenance/说明.txt', 'baseline/translation_provenance/LICENSE']
    for file in copies:
        src = WORK / file
        dst = DURABLE / file
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    for name in ('advfont', 'advfont2', 'sysfont'):
        for suffix in ('.proof.json', '.failures.json'):
            src = WORK / 'fonts_full' / (name + suffix)
            dst = DURABLE / 'fonts_full' / src.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    sources = ['project.py', 'layout_text.py', 'layout_tables.py', 'build_resources.py', 'build_native.py', 'beasts_explicit_wrap.S', 'verify_native_full.py', 'verify_release.py', 'verify_nameplates.py', 'supplement_translations.py', 'preview_raster.py', 'build_full_fonts.py', 'package_release.py', 'audit_semantics.py']
    for file in sources:
        dest = DURABLE / '本作专属复现资料' / file
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(WORK / file, dest)
    fonts_source = ROOT / 'resources/fonts/BeastsPrincesses_candidates_20261205'
    for src in fonts_source.iterdir():
        if src.is_file():
            dst = DURABLE / '字体来源与授权' / src.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    with zipfile.ZipFile(ARCHIVE) as z:
        (DURABLE / '安装说明.txt').write_bytes(z.read('安装说明.txt'))
        (DURABLE / '范围说明.md').write_bytes(z.read('docs/范围说明.md'))
    layout = load(WORK / 'layout/proof.json')['counts']
    font_profiles = load(WORK / 'font_preview_v2/preview_proof.json')['profiles']
    summary = {'status': 'built_and_static_verified_awaiting_user_runtime_acceptance', 'game': '猛獣たちとお姫様 for Nintendo Switch', 'patch_version': '1.0.1', 'title_id': TITLE, 'build_id': BUILD_ID, 'archive': str(ARCHIVE), 'archive_sha256': file_sha(ARCHIVE), 'archive_bytes': ARCHIVE.stat().st_size, 'body_versions': 47138, 'main_body_pages': 46340, 'alternate_body_versions': 798, 'titles_preserved': 69, 'choices_preserved': 212, 'soft_breaks': layout['soft_breaks'], 'script_layout_only_changes': report['counts']['changed_fields'], 'supplements': 185, 'gbnl_display_cells': 166, 'native_display_literals': 19, 'formal_gstl_values_checked': 168, 'required_characters_per_font': 3379, 'font_native': font, 'native_layout': native, 'final_zip': report, 'runtime_tested': False, 'accepted': False, 'durable_evidence': str(DURABLE), 'workspace_preserved': str(WORK), 'cleanup_performed': False}
    save(DURABLE / '最终交付记录.json', summary)
    markdown = f"{_ptp_config.value('text_data_e348f78d75')}{ARCHIVE}`\n- 大小：{ARCHIVE.stat().st_size:,} 字节。\n- SHA-256：`{file_sha(ARCHIVE)}`。\n- 适用日版游戏v1.0.0、内部版本0；Title ID `{TITLE}`，Build ID `{BUILD_ID}{_ptp_config.value('text_data_46f05f9a9d')}{layout['rows_1']}、两行{layout['rows_2']}、三行{layout['rows_3']}、四行{layout['rows_4']}{_ptp_config.value('text_data_875a9d97bf')}{native['counts']['additional_surface_cases']}组回看/全屏、{native['counts'].get('default_name_cases', 0)}{_ptp_config.value('text_data_f11af9bbea')}"
    (DURABLE / '制作与验证报告.md').write_text(markdown, encoding='utf-8')
    sidecar = ARCHIVE.with_suffix('.sha256')
    sidecar.write_text(file_sha(ARCHIVE) + '  ' + ARCHIVE.name + '\n', encoding='utf-8')
    (DURABLE / '归档文件校验.json').write_text(json.dumps({p.relative_to(DURABLE).as_posix(): file_sha(p) for p in DURABLE.rglob('*') if p.is_file() and p.name != '归档文件校验.json'}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    save(WORK / 'completed.json', summary)
    progress(f'v1.0.1制作与最终ZIP/原生CPU检查完成，成品{ARCHIVE.name}；报告已归档。未启动游戏，待用户实机验收；旧版及工作区保留。')
    print(ARCHIVE)
    print(file_sha(ARCHIVE))
    print(DURABLE)
if __name__ == '__main__':
    main()
