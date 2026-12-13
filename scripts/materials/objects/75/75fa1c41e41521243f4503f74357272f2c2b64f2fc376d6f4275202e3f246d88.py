"""Record the screenshot-confirmed failure and the newly installed candidate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
from pathlib import Path
import json
import re
from install_requested_page_layouts import ROOT, digest
WORK = ROOT / '_sully_layout_review'

def main():
    record = sorted((ROOT / '解析报告').glob('Eden_SullylandLog渲染与正文标点安装_*.json'))[-1]
    installed = json.loads(record.read_text('utf-8'))
    assert installed['version'] == '1.0.9'
    assert installed['status'] == 'installed_verified_waiting_runtime_test'
    mod = Path(installed['mod_directory'])
    for row in installed['files']:
        assert digest(mod / row['path']) == row['sha256']
    assert digest(Path(installed['delivery_zip'])) == installed['zip_sha256']
    assert sorted((p.name for p in mod.parent.iterdir())) == [mod.name]
    proof = json.loads((WORK / 'v109_independent_verification.json').read_text('utf-8'))
    cpu = json.loads((WORK / 'native_v109/renderer_cpu_verification.json').read_text('utf-8'))
    screenshot = Path(proof['feedback_screenshot'])
    assert screenshot.is_file()
    stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
    section = f"{_ptp_config.value('text_data_be7923b188')}{installed['mod_directory']}`，3载荷安装回读SHA256与成品一致，加载目录仅留v1.0.9。旧Mod备份：`{installed['old_mod_backup']}`。旧交付归档：`{installed.get('old_delivery_history', '')}{_ptp_config.value('text_data_d05883bd9b')}"
    report = ROOT / '解析报告/20261122_Sullyland_Log实际入口与正文标点修正.md'
    report.write_text('# Sullyland Log实际入口与正文标点修正\n\n' + f'记录时间：{stamp}。\n\n' + section + f'用户授权截图：`{screenshot}`\n\n' + f'截图SHA256：`{digest(screenshot)}`\n\n' + f'安装记录：`{record.relative_to(ROOT).as_posix()}`\n\n' + f"交付：`{installed['delivery_zip']}`\n\n" + f"ZIP SHA256：`{installed['zip_sha256']}`\n", encoding='utf-8')
    for path in (ROOT / '继续修复检查点.md', ROOT / '解析报告/20261121_用户反馈修复台账.md'):
        text = path.read_text('utf-8-sig')
        if path.name == '继续修复检查点.md':
            text = re.sub('^更新时间：.*$', f'更新时间：{stamp}。Sullyland v1.0.9已部署，待复测；v1.0.8 Log截图失败，其他批次未完成。', text, count=1, flags=re.MULTILINE)
        position = text.index('\n## ')
        path.write_text(text[:position] + '\n\n' + section + text[position:], encoding='utf-8')
    prior = ROOT / '解析报告/20261122_Sullyland正文log与遗漏消息节点修正.md'
    text = prior.read_text('utf-8')
    note = _ptp_config.value('text_data_830f9dfce8')
    text = text.replace('## 2026-11-22 Sullyland正文与log、遗漏消息节点修正：v1.0.8已部署，待复测', note + '## 历史：v1.0.8 Log被用户截图否定，遗漏节点的数据修正保留')
    prior.write_text(text, encoding='utf-8')
    status = _ptp_config.value('text_data_a7d02cffc9')
    (ROOT / '任务进度状态.txt').write_text(stamp + '：' + status + '\n', encoding='utf-8')
    with Path(_ptp_config.value('input_0676e110ce')).open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}：{status}\n')
    print(json.dumps({'report': str(report), 'installation': str(record), 'mod_directory': str(mod), 'files_verified': 3, 'screenshot': str(screenshot), 'runtime_tested': False}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
