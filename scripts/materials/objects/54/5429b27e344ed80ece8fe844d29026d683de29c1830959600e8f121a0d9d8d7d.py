import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_03a1bb7945'))
from wrap_common import *

def main():
    release = json.loads((REPORT / 'final-package-verification.json').read_text('utf8'))
    installed = json.loads((REPORT / 'eden-installation.json').read_text('utf8'))
    layout = json.loads((REPORT / 'layout-23-summary.json').read_text('utf8'))
    assert release['status'] == 'PASS_STATIC_READBACK'
    assert installed['status'] == 'installed_verified'
    assert release['sha256'] == installed['archive_sha256']
    entry_font = '霞鹜文楷'
    report = f"# 数乱digit 23字软换行修订交付记录\n\n记录时间 {now()}\n\nv1.1.1成品ZIP已完成静态回读并安装到Eden，实际游戏画面待用户验收。\n\n成品位于 `{release['path']}`。\n大小为{release['bytes']:,}字节，SHA-256为`{release['sha256']}`。\n适用Nintendo Switch日版v1.0.0、内部版本0，Title ID为`{TITLE}`。\nBuild ID为`9444CA65885DA9828C57BFCDF369C0301B748947000000000000000000000000`。\n\n以实际v1.1.0成品ZIP为文字与资源基线，其SHA-256为`{BASELINE_SHA}{_ptp_config.value('text_data_d6369bf0d3')}{entry_font}{_ptp_config.value('text_data_1ac314dae9')}{installed['mod_directory']}`。\n358项安装文件逐项SHA-256与新版ZIP一致。\n旧v1.1.0模组已完整移到加载目录以外的`{installed['backup_mod_directory']}{_ptp_config.value('text_data_dc9a97d2fc')}"
    (REPORT / '最终交付报告.md').write_text(report, encoding='utf8')
    sidecar = Path(release['path']).with_suffix('.说明.txt')
    sidecar.write_text(f"{_ptp_config.value('text_data_7cf680b504')}{installed['mod_directory']}\nSHA-256 {release['sha256']}\nruntime_tested: false，实际画面待用户验收。\n", encoding='utf8')
    state = json.loads((REPORT / 'task-state.json').read_text('utf8'))
    state.update(completed_at=now(), final_report=str(REPORT / '最终交付报告.md'), pending='User runtime visual acceptance', cleanup_performed=False, unresolved_build_checks=[])
    save(REPORT / 'task-state.json', state)
    progress(f"v1.1.1交付与Eden更新完成，正式ZIP为{release['path']}，SHA256 {release['sha256']}；复核35,372页、调整6,968页，每行≤23字、每页≤3行；最终报告已记录，等待用户运行画面验收。")
    print(str(REPORT / '最终交付报告.md'))
if __name__ == '__main__':
    main()
