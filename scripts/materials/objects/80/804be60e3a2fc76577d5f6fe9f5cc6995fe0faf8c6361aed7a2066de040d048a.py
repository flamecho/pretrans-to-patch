"""Persist the completed BWS candidate and installation checkpoint."""
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / _ptp_config.value('input_1f1bc03fdd')

def main():
    build = json.loads((OUT / 'build_summary.json').read_text('utf-8'))
    verify = json.loads((OUT / 'independent_verification.json').read_text('utf-8'))
    installation = ROOT / '解析报告/Eden_BWS补丁安装_20261122_213434.json'
    install = json.loads(installation.read_text('utf-8'))
    assert install['status'] == 'installed_verified'
    assert build['archive_sha256'] == verify['archive_sha256'] == install['archive_sha256']
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    short = _ptp_config.value('text_data_aed3b81dea')
    progress = Path(_ptp_config.value('input_d65d92d1cd'))
    with progress.open('a', encoding='utf-8') as f:
        f.write('\n- ' + stamp + '：' + short + '\n')
    with (ROOT / '任务进度状态.txt').open('a', encoding='utf-8') as f:
        f.write('\n' + stamp + '：' + short + '\n')
    checkpoint = ROOT / '继续修复检查点.md'
    text = checkpoint.read_text('utf-8')
    marker = '## 2026-11-22 BWS v0.2.0 已安装，待复测'
    block = marker + '\n\n- ' + short + '\n- 当前成品：`' + build['archive'] + '`，18,753,632字节，SHA256 `' + build['archive_sha256'] + '`。\n- 报告：`解析报告/20261122_BWS_缺字换行与显示文字修复.md`；安装记录：`解析报告/Eden_BWS补丁安装_20261122_213434.json`。\n\n'
    if marker not in text:
        text = text.replace('# 当前修复检查点\n', '# 当前修复检查点\n\n' + block, 1)
        checkpoint.write_text(text, encoding='utf-8')
    ledger = ROOT / '解析报告/20261121_用户反馈修复台账.md'
    text = ledger.read_text('utf-8')
    old = '| BLACK WOLVES SAGA -Weiβ und Schwarz- | 缺字；类似 Sullyland 的提前换行；默认名未汉化 | 待修复：原生 FFU 查表与全部字体、最大行宽、默认名 |'
    new = _ptp_config.value('text_data_41c20fdd07')
    assert old in text or new in text
    text = text.replace(old, new)
    if marker not in text:
        text = text.replace('# 2026-11-21 用户反馈修复台账\n', '# 2026-11-21 用户反馈修复台账\n\n' + block, 1)
    ledger.write_text(text, encoding='utf-8')
    source_report = ROOT / '解析报告/BLACK WOLVES SAGA -Weiβ und Schwarz-_解析报告.md'
    text = source_report.read_text('utf-8')
    if marker not in text:
        text += '\n' + block
        source_report.write_text(text, encoding='utf-8')
    index = Path(_ptp_config.value('input_07b643431f'))
    text = index.read_text('utf-8')
    row = _ptp_config.value('text_data_6fc48bf1b1')
    if row not in text:
        text = text.replace('|---|---|---|\n', '|---|---|---|\n' + row + '\n', 1)
    text = text.replace(_ptp_config.value('original_text_29932ddfe6'), _ptp_config.value('replacement_text_09045582dc'))
    text = text.replace(_ptp_config.value('original_text_111bc4df4f'), _ptp_config.value('replacement_text_0c263d769f'))
    if marker not in text:
        text += '\n' + block
    index.write_text(text, encoding='utf-8')
    result = {'completed_at': stamp, 'status': 'installed_candidate_waiting_user_runtime_feedback', 'archive': build['archive'], 'archive_sha256': build['archive_sha256'], 'installation_report': str(installation), 'runtime_tested': False, 'other_batch_tasks_complete': False}
    (OUT / 'delivery_checkpoint.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
