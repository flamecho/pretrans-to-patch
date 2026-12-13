"""Make the verified candidate reviewable while leaving running Eden untouched."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
from pathlib import Path
import json
import shutil
import re
from install_requested_page_layouts import ROOT, DELIVERY, checked, digest
WORK = ROOT / '_sully_layout_review'

def main():
    proof = json.loads((WORK / 'v110_independent_verification.json').read_text('utf-8'))
    cpu = json.loads((WORK / 'native_v110/cstm_cpu_verification.json').read_text('utf-8'))
    assert proof['status'] == 'verified_ready_to_install'
    source = WORK / 'repair_v1.0.10.zip'
    assert digest(source) == proof['zip_sha256']
    delivery = checked(DELIVERY / 'Sullyland Nursery Rhyme_简体中文补丁_v1.0.10_当前定制Log修正版.zip', DELIVERY)
    if not delivery.exists():
        shutil.copyfile(source, delivery)
    assert digest(delivery) == proof['zip_sha256']
    installations = sorted((ROOT / '解析报告').glob('Eden_Sullyland当前定制Log安装_*.json'))
    installed = json.loads(installations[-1].read_text('utf-8')) if installations else None
    if installed:
        assert installed['version'] == '1.0.10'
        assert installed['status'] == 'installed_verified_waiting_runtime_test'
        for row in installed['files']:
            assert digest(Path(installed['mod_directory']) / row['path']) == row['sha256']
    stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
    report = ROOT / '解析报告/20261122_Sullyland_当前定制Log实例修正.md'
    report.write_text(f"# Sullyland当前定制Log实例修正候选\n\n记录时间：{stamp}{_ptp_config.value('text_data_3667ab3a20')}" + (f"安装：`{installed['mod_directory']}`，三份载荷安装回读SHA256一致，旧Mod备份：`{installed['old_mod_backup']}`。等待实际画面验证。\n\n" if installed else '安装尚未执行。\n\n') + f"交付：`{delivery}`\n\nZIP SHA256：`{proof['zip_sha256']}`\n\n截图：`.screenshots/20261122_134408_Sullyland_v109_feedback.png`\n\n实例捕获：`_sully_layout_review/v109_actual_cstm_log_instance.json`\n\n复现：`capture_cstm_log_instance.py`、`build_native_cstm_log_v110.py`、`verify_cstm_log_v110.py`、`package_cstm_log_v110.py`。\n安装入口：`tools/install_sully_cstm_log_v110.py`，要求Eden退出后执行。\n", encoding='utf-8')
    status = _ptp_config.value('text_data_dc1e3a981e') + ('已装入Eden并回读3载荷SHA，' if installed else '尚未安装，') + '待实际画面验证；没有自行启动游戏，新版本runtime_tested:false。其余批次未完成。'
    (ROOT / '任务进度状态.txt').write_text(stamp + '：' + status + '\n', encoding='utf-8')
    with Path(_ptp_config.value('input_4a26efa00f')).open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}：{status}\n')
    prior = ROOT / '解析报告/20261122_Sullyland_Log实际入口与正文标点修正.md'
    text = prior.read_text('utf-8')
    note = _ptp_config.value('text_data_0c8e2fa66b')
    if '13:44:08用户再次授权截图确认v1.0.9' not in text:
        position = text.index('\n## ')
        prior.write_text(text[:position] + note + text[position:], encoding='utf-8')
    journal = {'created_at': stamp, 'patch_version': '1.0.10', 'status': 'installed_waiting_runtime_test' if installed else 'candidate_delivered_pending_runtime_test', 'source': str(source), 'delivery_zip': str(delivery), 'zip_sha256': proof['zip_sha256'], 'report': str(report), 'runtime_tested': False}
    (WORK / 'v110_staged_delivery.json').write_text(json.dumps(journal, ensure_ascii=False, indent=2), encoding='utf-8')
    checkpoint = ROOT / '继续修复检查点.md'
    current = checkpoint.read_text('utf-8-sig')
    current = re.sub('^更新时间：.*$', f'更新时间：{stamp}。Sullyland v1.0.10已安装，待真实画面验证；其余批次未完成。', current, count=1, flags=re.MULTILINE)
    position = current.index('\n## ')
    section = _ptp_config.value('text_data_ea338e521f')
    checkpoint.write_text(current[:position] + section + current[position:], encoding='utf-8')
    print(json.dumps(journal, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
