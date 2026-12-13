"""Record the repaired inline dictionary linkage and the user's latest wrap policy."""
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
from pathlib import Path
import hashlib
import json
import re
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '_sully_layout_review'

def main():
    record = sorted((ROOT / '解析报告').glob('Eden_Sullyland辞典与25字安装_*.json'))[-1]
    installation = json.loads(record.read_text('utf-8'))
    assert installation['status'] == 'installed_verified_waiting_runtime_test'
    mod = Path(installation['mod_directory'])
    for row in installation['files']:
        assert hashlib.sha256((mod / row['path']).read_bytes()).hexdigest() == row['sha256']
    assert hashlib.sha256(Path(installation['delivery_zip']).read_bytes()).hexdigest() == installation['zip_sha256']
    assert sorted((p.name for p in mod.parent.iterdir())) == [mod.name]
    verified = json.loads((WORK / 'v107_independent_verification.json').read_text('utf-8'))
    cpu = json.loads((WORK / 'native/dictionary_all_cpu_verification.json').read_text('utf-8'))
    stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
    section = f"{_ptp_config.value('text_data_820faedc94')}{installation['mod_directory']}`，两份CPK和一份ExeFS IPS安装后回读SHA256一致，旧版Mod备份：`{installation['old_mod_backup']}`。安装记录：`{record.relative_to(ROOT).as_posix()}{_ptp_config.value('text_data_53973d6117')}"
    report = ROOT / '解析报告/20261122_Sullyland对白辞典与25字填行修正.md'
    report.write_text('# Sullyland对白辞典与25字填行修正\n\n' + f'记录时间：{stamp}。\n\n' + section + f"交付：`{installation['delivery_zip']}`\n\nZIP SHA256：`{installation['zip_sha256']}`\n", encoding='utf-8')
    for path in (ROOT / '继续修复检查点.md', ROOT / '解析报告/20261121_用户反馈修复台账.md'):
        text = path.read_text('utf-8-sig')
        if path.name == '继续修复检查点.md':
            text = re.sub('^更新时间：.*$', f'更新时间：{stamp}。Sullyland v1.0.7已部署，待用户复测；整批其他任务仍未完成。', text, count=1, flags=re.MULTILINE)
        position = text.index('\n## ')
        path.write_text(text[:position] + '\n\n' + section + text[position:], encoding='utf-8')
    status = _ptp_config.value('text_data_008aa82c29')
    (ROOT / '任务进度状态.txt').write_text(status + '\n', encoding='utf-8')
    with Path(_ptp_config.value('input_3b303498a0')).open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}：{status}\n')
    print(json.dumps({'report': str(report), 'installation': str(record), 'files_verified': 3, 'dictionary_native_checks': cpu['native_trigger_checks'], 'runtime_tested': False}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
