"""Record verified deployment and leave the remaining batch status intact."""
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
from pathlib import Path
import hashlib
import json
import re
ROOT = Path(__file__).resolve().parents[1]
LOG = Path(_ptp_config.value('input_5f4ac8ad76'))

def main():
    record = sorted((ROOT / '解析报告').glob('Eden_统一字号与整页换行安装_*.json'))[-1]
    installation = json.loads(record.read_text('utf-8'))
    assert all((p['status'] == 'installed_verified_waiting_runtime_test' for p in installation['patches']))
    for item in installation['patches']:
        root = Path(item['mod_directory'])
        assert [p.name for p in root.parent.iterdir()] == [root.name]
        for row in item['files']:
            assert hashlib.sha256((root / row['path']).read_bytes()).hexdigest() == row['sha256']
        assert hashlib.sha256(Path(item['delivery_zip']).read_bytes()).hexdigest() == item['source_zip_sha256']
    magic = json.loads((ROOT / _ptp_config.value('input_84177251bb')).read_text('utf-8'))
    sully = json.loads((ROOT / '_sully_layout_review/requested_reflow_independent_verification.json').read_text('utf-8'))
    reflow = json.loads((ROOT / '_sully_layout_review/requested_reflow_verification.json').read_text('utf-8'))
    stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
    paragraph = f"{_ptp_config.value('text_data_4ab9440a25')}{reflow['before']['unnecessary_early_breaks']}{_ptp_config.value('text_data_7cc6135d5f')}"
    section = f"{_ptp_config.value('text_data_bf4fbaf426')}{reflow['before']['unnecessary_early_breaks']}{_ptp_config.value('text_data_7feecb6fcd')}{record.relative_to(ROOT).as_posix()}`；旧Mod备份：`{installation['backup_directory']}`；旧ZIP历史目录：`{installation['delivery_history']}{_ptp_config.value('text_data_a2c657adbf')}"
    report = ROOT / '解析报告/20261122_魔女与Sullyland整页字号修正.md'
    report.write_text('# 魔女与Sullyland整页字号修正\n\n' + f'记录时间：{stamp}。\n\n' + section + '交付包：\n\n' + ''.join((f"- `{p['delivery_zip']}`，SHA256 `{p['source_zip_sha256']}`。\n" for p in installation['patches'])), encoding='utf-8')
    checkpoint = ROOT / '继续修复检查点.md'
    text = checkpoint.read_text('utf-8-sig')
    text = re.sub('^更新时间：.*$', f'更新时间：{stamp}。本次两作请求已部署，等待用户复测；整批任务仍未完成，每三分钟记录进度。', text, count=1, flags=re.MULTILINE)
    text = text.replace(_ptp_config.value('original_text_64b9084c98'), _ptp_config.value('replacement_text_48445add38'), 1)
    first_section = text.index('\n## ')
    checkpoint.write_text(text[:first_section] + '\n\n' + section + text[first_section:], encoding='utf-8')
    ledger = ROOT / '解析报告/20261121_用户反馈修复台账.md'
    text = ledger.read_text('utf-8-sig')
    first_section = text.index('\n## ')
    ledger.write_text(text[:first_section] + '\n\n' + section + text[first_section:], encoding='utf-8')
    (ROOT / '任务进度状态.txt').write_text(paragraph + '\n', encoding='utf-8')
    with LOG.open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}：{paragraph}\n')
    print(json.dumps({'report': str(report), 'installation_record': str(record), 'installed_payloads_verified': sum((len(p['files']) for p in installation['patches'])), 'runtime_tested': False}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
