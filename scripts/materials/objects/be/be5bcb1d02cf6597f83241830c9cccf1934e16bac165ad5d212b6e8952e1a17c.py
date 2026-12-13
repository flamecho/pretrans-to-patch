"""Record the delivered BWS glossary patch without altering other batch statuses."""
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / _ptp_config.value('input_8c97ab13fb')

def main():
    build = json.loads((OUT / 'build_summary.json').read_text('utf-8'))
    verify = json.loads((OUT / 'independent_verification.json').read_text('utf-8'))
    install_path = ROOT / '解析报告/Eden_BWS辞典补丁安装_20261122_230549.json'
    install = json.loads(install_path.read_text('utf-8'))
    assert build['archive_sha256'] == verify['archive_sha256'] == install['archive_sha256']
    assert install['status'] == 'installed_verified'
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    note = _ptp_config.value('text_data_bb7699d47f')
    marker = '## 2026-11-22 BWS v0.2.1 辞典补译已安装'
    block = marker + '\n\n- ' + note + '\n- 报告：`解析报告/20261122_BWS_辞典补译与读音移除.md`；安装：`解析报告/Eden_BWS辞典补丁安装_20261122_230549.json`。\n\n'
    for path in (ROOT / '任务进度状态.txt', Path(_ptp_config.value('input_5f75fae596'))):
        with path.open('a', encoding='utf-8') as f:
            f.write('\n' + stamp + '：' + note + '\n')
    for path, heading in ((ROOT / '继续修复检查点.md', '# 当前修复检查点\n'), (ROOT / '解析报告/20261121_用户反馈修复台账.md', '# 2026-11-21 用户反馈修复台账\n')):
        text = path.read_text('utf-8')
        if marker not in text:
            text = text.replace(heading, heading + '\n' + block, 1)
        if path.name.endswith('台账.md'):
            old = _ptp_config.value('text_data_2bada031bf')
            new = _ptp_config.value('text_data_bdbc283285')
            assert old in text or new in text
            text = text.replace(old, new)
        path.write_text(text, encoding='utf-8')
    report = ROOT / '解析报告/BLACK WOLVES SAGA -Weiβ und Schwarz-_解析报告.md'
    text = report.read_text('utf-8')
    old = '**本作无 用語辞典载体**'
    replacement = '**旧“本作无用语辞典载体”结论错误：2026-11-22已确认SCRIPT/10.DAT与SCRIPT_fd/10.DAT为本作专用辞典，v0.2.1已补译244条**'
    text = text.replace(old, replacement)
    if marker not in text:
        text += '\n' + block
    report.write_text(text, encoding='utf-8')
    index = Path(_ptp_config.value('input_48fe83e96b'))
    text = index.read_text('utf-8')
    old = _ptp_config.value('text_data_ed5ada7d36')
    new = _ptp_config.value('text_data_9e3d271144')
    assert old in text or new in text
    text = text.replace(old, new)
    if marker not in text:
        text += '\n' + block
    text = text.replace(_ptp_config.value('original_text_802f1a1d73'), _ptp_config.value('replacement_text_c1d3167f7e'))
    index.write_text(text, encoding='utf-8')
    result = {'status': 'installed_candidate_waiting_user_runtime_feedback', 'completed_at': stamp, 'archive': build['archive'], 'archive_sha256': build['archive_sha256'], 'installation': str(install_path), 'runtime_tested': False, 'other_batch_tasks_complete': False}
    (OUT / 'delivery_checkpoint.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
