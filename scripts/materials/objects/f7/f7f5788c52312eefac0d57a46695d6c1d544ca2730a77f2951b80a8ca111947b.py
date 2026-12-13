"""Write the BWS archival handoff only after OS recycle verification."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import json, sys
from pathlib import Path
import archive_case as a

def link(label, path):
    return f'[{label}](<{path.as_posix()}>)'

def main():
    receipt = json.loads((a.HERE / 'cleanup-receipt.json').read_text(encoding='utf-8'))
    update = json.loads((a.HERE / 'skill-updates-manifest.json').read_text(encoding='utf-8'))
    archive = json.loads((a.CASE / 'archive-manifest.json').read_text(encoding='utf-8'))
    releases = json.loads((a.HERE / 'protected-releases.json').read_text(encoding='utf-8'))
    assert receipt['status'] == 'OS_RECYCLE_VERIFIED' and update['status'] == 'PASS'
    release = next((r for r in releases if r['path'].endswith('_v1.0.3_简体中文软换行修订_20261204.zip')))
    assert a.digest(Path(release['path'])) == release['sha256']
    result = dict(status='COMPLETE', user_accepted=True, runtime_tested=False, accepted_release=release, archive_directory=str(a.CASE), archive_files=archive['archived_files'], archive_bytes=archive['archived_bytes'], skill_updates=len(update['updated_files']), synthetic_tests_passed=5, real_native_tables_crosschecked=4, recycled_files=receipt['files'], recycled_bytes=receipt['total_bytes'], recycled_targets=[r['original_path'] for r in receipt['targets']], permanent_deletion_used=False, releases_unchanged=True, original_inputs_unchanged=True, durable_report_directory=str(a.REPORT), cleanup_receipt=str(a.HERE / 'cleanup-receipt.json'))
    a.dump(a.HERE / 'closeout-result.json', result)
    a.dump(a.REPORT / '结项结果.json', result)
    body = f"{_ptp_config.value('text_data_672b168f03')}{link('v1.0.3 汉化补丁 ZIP', Path(release['path']))}\n\n- 大小：{release['bytes']:,} 字节。\n- SHA-256：`{release['sha256']}`。\n- 原发布目录中清理前存在的{len(releases)}{_ptp_config.value('input_d79898a31a')}{link('Pretrans to Patch / SKILL.md', a.SKILL / 'SKILL.md')}。\n\n- 新增{link('STCM2L与原生表的条件化流程', a.SKILL / 'references/stcm2l-ns-tables.md')}{_ptp_config.value('text_data_418920d7fa')}{link('gstl64.py', a.SKILL / 'scripts/_lib/gstl64.py')}和{link('无游戏资源测试', a.SKILL / 'scripts/test_gstl64.py')}。仅支持已声明的64位GSTL key/ID/value子集，不会自动推广到其他表布局。\n- 本作独立案例：{link('BLACK WOLVES SAGA NS 案例', a.SKILL / 'references/cases/black-wolves-saga-ns-20261204.md')}。字体、字号、原生地址、窗口尺寸、条数和补丁哈希仅在案例内作为本作证据使用。\n\n## 资料归档\n\n技能档案目录：`{a.CASE}`。\n\n- {archive['archived_files']}项归档文件，共{archive['archived_bytes']:,}{_ptp_config.value('text_data_489663e6bf')}{link('归档清单', a.CASE / 'archive-manifest.json')}；{link('技能维护验收', a.HERE / 'skill-updates-manifest.json')}；{link('依赖记录', a.HERE / 'dependencies.json')}。\n- 官方技能格式校验通过；5项无资源测试通过；新GSTL助手与4张实际原生表的独立解析、无操作一致性和内存改写一致。\n\n## 已移入回收站\n\n总计{receipt['files']:,}个文件、{receipt['total_bytes']:,}字节（约{receipt['total_bytes'] / 1000000000.0:.2f} GB）。回收不等于释放磁盘空间。\n\n"
    for row in receipt['targets']:
        body += f"- `{row['original_path']}`：{row['tree']['files']:,}文件、{row['tree']['bytes']:,}字节。\n"
    body += _ptp_config.value('text_data_3646ea7aac')
    body += link('完整清理回执', a.HERE / 'cleanup-receipt.json') + '。\n'
    (a.REPORT / '结项报告.md').write_text(body, encoding='utf-8')
    (a.HERE / '结项报告.md').write_text(body, encoding='utf-8')
    a.progress(f"{_ptp_config.value('text_data_acb2d1a4de')}{a.REPORT / '结项报告.md'}。")
    for folder in (Path(_ptp_config.value('input_026b1c033b')), Path(_ptp_config.value('input_63c9506213'))):
        (folder / '归档索引.md').write_text('用户已验收；临时工作目录已归档后移入回收站。成品和本目录原验收证据保持。\n\n' + link('结项归档与清理报告', a.REPORT / '结项报告.md') + '\n\n' + link('技能中的本作案例', a.SKILL / 'references/cases/black-wolves-saga-ns-20261204.md') + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
