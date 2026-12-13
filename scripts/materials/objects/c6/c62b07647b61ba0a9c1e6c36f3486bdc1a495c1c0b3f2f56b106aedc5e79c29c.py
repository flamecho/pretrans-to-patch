"""Retain final acceptance evidence only after the exact ZIP passes readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from inspect_baseline import progress

def main():
    reports = WORK / 'reports'
    identity = json.loads((reports / 'release_identity.json').read_text(encoding='utf-8'))
    verified = json.loads((reports / 'final_package_verification.json').read_text(encoding='utf-8'))
    package = Path(identity['path'])
    with package.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    assert digest == identity['sha256'] == verified['package_sha256']
    assert package.stat().st_size == identity['bytes'] == verified['package_bytes']
    assert Path(verified['package']).resolve() == package.resolve()
    assert verified['runtime_tested'] is False and all(verified['checks'].values())
    assert verified['checks']['all_resources_read_back']
    with zipfile.ZipFile(package) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
    audit = json.loads((reports / 'final_visible_surface_audit.json').read_text(encoding='utf-8'))
    assert not audit['unclassified_kana'] and (not audit['widget_width_review'])
    assert not json.loads((reports / 'wrap_unresolved_final.json').read_text(encoding='utf-8'))
    assert not json.loads((reports / 'late_layout_review.json').read_text(encoding='utf-8'))
    durable = WORK.parent / '解析报告/神々の悪戯_Unite_修订_20261205'
    evidence = durable / ('v' + manifest['version'] + '_交付证据')
    evidence.mkdir(parents=True, exist_ok=True)
    names = ('source_identity.json', 'program_identity.json', 'exefs_identity.json', 'database_archive.json', 'text_preflight.json', 'translation_corrections.jsonl', 'supplement_applied_release_v2.json', 'native_supplements_applied_final.json', 'wrap_stats_final.json', 'wrap_ledger_final.json', 'wrap_unresolved_final.json', 'late_translation_merge.json', 'manual_monologue_00_31.json', 'manual_monologue_32_63.json', 'manual_monologue_64_95.json', 'late_layout_ledger.json', 'late_phrase_overrides.json', 'late_layout_review.json', 'late_wording_corrections.json', 'late_controller_audit.json', 'late_monologue_components.json', 'auxiliary_layout_consumers.asm.txt', 'han_only_supplements.json', 'han_same_form_preserved.json', 'latin_title_supplements.json', 'latin_symbols_preserved.json', 'default_font_bindings.json', 'font_production.json', 'final_font_repertoire_audit.json', 'final_visible_surface_audit.json', 'font_stream_contracts.json', 'font_user_neo_zhisong_bold_20261206.json', 'dynamic_font_readback_diagnosis.json', 'final_package_verification.json')
    for name in names:
        shutil.copy2(reports / name, evidence / name)
    for name in ('说明.txt', 'LICENSE'):
        shutil.copy2(WORK / 'database' / name, evidence / ('译库_' + name))
    preview = WORK / 'preview/user_neo_zhisong_bold_20261206_v2/原版_常规_加粗_实际字库十字对比.png'
    shutil.copy2(preview, evidence / preview.name)
    code = evidence / '最终验证源码'
    code.mkdir(exist_ok=True)
    for name in ('verify_release.py', 'package_release.py', 'close_release.py', 'build_packaged_fonts.py', 'diagnose_font_readback.py'):
        shutil.copy2(WORK / 'scripts' / name, code / name)
    identity['verification'] = 'passed exact archive readback; runtime not tested'
    identity['verification_report'] = str(evidence / 'final_package_verification.json')
    identity['completed_at'] = datetime.now().astimezone().isoformat(timespec='seconds')
    (reports / 'release_identity.json').write_text(json.dumps(identity, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copy2(reports / 'release_identity.json', evidence / 'release_identity.json')
    summary = f"# 神々の悪戯 Unite Edition v{manifest['version']} 交付报告\n\n状态：七项补丁资源已完成，确切ZIP独立静态回读通过；游戏运行画面待用户验证。\n记录时间：{identity['completed_at']}。`runtime_tested: false`。\n\n## 成品与适用版本\n\n- 补丁：`{package}`\n- 文件大小：{identity['bytes']} 字节（{identity['bytes'] / 1024 / 1024:.2f} MiB）。\n- SHA-256：`{digest}`。\n- Nintendo Switch Title ID：`01006530151F0000`。\n- 原版主程序 Build ID：`{manifest['source_main_build_id']}{_ptp_config.value('text_data_cb2b7daaf2')}{manifest['resource_field_edits']}{_ptp_config.value('text_data_c8881c42d5')}{manifest['sdf_characters']}{_ptp_config.value('text_data_9a41d1b2cd')}{evidence}`。\n"
    filename = f"最终交付_v{manifest['version']}_20261206.md"
    (durable / filename).write_text(summary, encoding='utf-8')
    package.with_suffix('.验收报告.md').write_text(summary, encoding='utf-8')
    package.with_suffix('.zip.sha256').write_text(f'{digest}  {package.name}\n', encoding='utf-8')
    progress(f"v{manifest['version']}七项资源确切ZIP全部静态回读通过，成品与验收报告已交付；runtime_tested=false，运行画面待用户验证；未安装、未清理。")
    print(json.dumps(identity, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
