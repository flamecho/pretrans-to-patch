import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_c2e224cd1f'))
from revision_common import *

def main():
    check = json.loads((REPORT / 'final-package-verification.json').read_text('utf8'))
    assert check['status'] == 'PASS_STATIC_READBACK'
    release = Path(check['path'])
    assert release.exists()
    fonts = json.loads((REPORT / 'full-font-bake-manifest.json').read_text('utf8'))['profiles']
    ui_count = len(json.loads((REPORT / 'ui-container-carrier-audit.json').read_text('utf8'))['containers'])
    state = json.loads((REPORT / 'task-state.json').read_text('utf8'))
    state['known_followups'] = ['用户运行验收；本次受约束未启动游戏、模拟器或实机。', '图片文字按要求排除。', '继承ITEM/QT资源完整运行可达性未作证明。']
    state['latest_report'] = str(REPORT / '最终交付报告.md')
    state['font_preview_approved'] = True
    save(REPORT / 'task-state.json', state)
    profile_lines = '\n'.join((f"| {p['id']} | {p['face']} | {p['output_rows']} | {(len(p['native_mapping_repairs']) if 'native_mapping_repairs' in p else 0)} |" for p in fonts))
    report = f"# 数乱digit：补译、字体及软换行修订最终报告\n\n记录时间：{now()}。当前状态：新版补丁已交付，成品ZIP静态回读通过；字体预览已获用户确认，成品尚待用户运行验收。\n\n## 成品\n\n- 路径：`{release}`\n- 大小：{check['bytes']:,}字节（{check['bytes'] / 1048576:.2f} MiB）。\n- SHA-256：`{check['sha256']}{_ptp_config.value('text_data_52783e26ee')}{profile_lines}{_ptp_config.value('text_data_72578304ab')}{ui_count}{_ptp_config.value('text_data_ebe1fd3d88')}{REPORT / 'previews/final-dds-layout-check.png'}{_ptp_config.value('text_data_e5fe5c0705')}"
    path = REPORT / '最终交付报告.md'
    path.write_text(report, encoding='utf8')
    release.with_suffix('.说明.md').write_text(report, encoding='utf8')
    progress(f'已完成最终中文交付报告与同名说明/验收清单：{path}。正式ZIP静态回读通过，runtime_tested=false，最终验收待用户；原始资料、旧版补丁及本轮资料均保留。')
    print(path, flush=True)
if __name__ == '__main__':
    main()
