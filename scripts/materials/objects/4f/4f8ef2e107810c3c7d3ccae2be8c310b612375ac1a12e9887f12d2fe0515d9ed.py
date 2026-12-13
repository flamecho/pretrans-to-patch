"""Record the two reproduced defects and the new installed candidate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
from pathlib import Path
import json
import re
from install_requested_page_layouts import ROOT, digest
WORK = ROOT / '_sully_layout_review'

def main():
    record = sorted((ROOT / '解析报告').glob('Eden_Sullyland正文与log换行安装_*.json'))[-1]
    installation = json.loads(record.read_text('utf-8'))
    assert installation['status'] == 'installed_verified_waiting_runtime_test'
    mod = Path(installation['mod_directory'])
    for row in installation['files']:
        assert digest(mod / row['path']) == row['sha256']
    assert digest(Path(installation['delivery_zip'])) == installation['zip_sha256']
    assert sorted((p.name for p in mod.parent.iterdir())) == [mod.name]
    verified = json.loads((WORK / 'v108_independent_verification.json').read_text('utf-8'))
    cpu = json.loads((WORK / 'native_v108/route_cpu_verification.json').read_text('utf-8'))
    normal_lengths = '/'.join(map(str, verified['reported_dialogue_outputs'][0]['line_characters']))
    custom_lengths = '/'.join(map(str, verified['reported_dialogue_outputs'][1]['custom_name_line_characters']))
    stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
    section = f"{_ptp_config.value('text_data_6e1af03c50')}{verified['counts']['node_native_outputs_checked']}项正文/log纯CPU输出，原句两条姓名分支默认姓名均为{normal_lengths}字，自定义10字姓名分支为{custom_lengths}{_ptp_config.value('text_data_091526dc2a')}{verified['counts']['existing_dialogue_fields_preserved']}个原对白字段与{verified['counts']['other_live_string_references_preserved']}处其他活跃字符串引用。CPK内105个成员、指令区及7条IPS记录已从成品独立回读。\n- Eden已换入`{installation['mod_directory']}`，3个载荷安装后SHA256与成品一致，加载目录仅留v1.0.8。旧Mod备份：`{installation['old_mod_backup']}`。旧交付包归档：`{installation.get('old_delivery_history', '')}{_ptp_config.value('text_data_dab2f9b8c2')}"
    report = ROOT / '解析报告/20261122_Sullyland正文log与遗漏消息节点修正.md'
    report.write_text('# Sullyland正文、log及遗漏消息节点修正\n\n' + f'记录时间：{stamp}。\n\n' + section + '原句原生输出（`#n`为引擎换行，游戏中应显示为两行）：\n\n' + '```text\n' + verified['reported_dialogue_outputs'][0]['output'] + '\n```\n\n' + f'安装记录：`{record.relative_to(ROOT).as_posix()}`\n\n' + f"交付：`{installation['delivery_zip']}`\n\n" + f"ZIP SHA256：`{installation['zip_sha256']}`\n", encoding='utf-8')
    for path in (ROOT / '继续修复检查点.md', ROOT / '解析报告/20261121_用户反馈修复台账.md'):
        text = path.read_text('utf-8-sig')
        if path.name == '继续修复检查点.md':
            text = re.sub('^更新时间：.*$', f'更新时间：{stamp}。Sullyland v1.0.8已部署，待用户复测；v1.0.7已被否定，其他批次未完成。', text, count=1, flags=re.MULTILINE)
        position = text.index('\n## ')
        path.write_text(text[:position] + '\n\n' + section + text[position:], encoding='utf-8')
    old_report = ROOT / '解析报告/20261122_Sullyland对白辞典与25字填行修正.md'
    text = old_report.read_text('utf-8')
    note = _ptp_config.value('text_data_2e21babb43')
    text = text.replace('## 2026-11-22 Sullyland对白辞典联动与直接25字填行：v1.0.7已部署，待复测', note + '\n## 历史：v1.0.7已被用户运行复测否定')
    old_report.write_text(text, encoding='utf-8')
    status = _ptp_config.value('text_data_e46b85be19')
    (ROOT / '任务进度状态.txt').write_text(status + '\n', encoding='utf-8')
    with Path(_ptp_config.value('input_467d469887')).open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}：{status}\n')
    print(json.dumps({'report': str(report), 'installation': str(record), 'files_verified': len(installation['files']), 'node_messages': verified['counts']['complete_node_messages_verified'], 'native_outputs': verified['counts']['node_native_outputs_checked'], 'runtime_tested': False}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
