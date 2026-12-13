raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d8ac133a9e as _ptp_config
from project_common import *
import shutil
import subprocess
FILES = ['sharedassets0.assets', 'resources.assets', 'level0', 'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll']
BASE = ROOT / 'build/candidate-v8-choice-fix/The_Hand_of_the_Crownbearer_Data'
STAGE = ROOT / 'build/candidate-v9-name-menu-fix/The_Hand_of_the_Crownbearer_Data'
REGRESSION = ANALYSIS / 'regression-name-menu-20261207'

def main():
    assert not STAGE.exists(), 'Preserve prior candidates'
    previous = load(ANALYSIS / 'regression-choice-loading-20261207/release-artifact.v8.json')
    assert sha(previous['path']) == previous['sha256']
    for filename in FILES:
        if filename == 'Managed/Assembly-CSharp.dll':
            continue
        target = STAGE / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BASE / filename, target)
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    helper = helpers / 'PatchNameMenuV9.exe'
    compiler = Path(_ptp_config.value('input_e56f9552b7'))
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{helper}', f"/reference:{helpers / 'Mono.Cecil.dll'}", str(ROOT / 'PatchNameMenu.cs')], check=True)
    subprocess.run([str(helper), str(BASE / 'Managed/Assembly-CSharp.dll'), str(BASE / 'Managed/Utage.dll'), str(STAGE / 'Managed/Assembly-CSharp.dll')], check=True)
    write(REGRESSION / 'candidate-v9.json', {'baseline': str(BASE), 'stage': str(STAGE), 'runtime_tested': False, 'patch_points': ['inputPanelSet.OnEnable: exact original default name only', 'inputPanelSet.jumpSet: ShowMenuButton after inputTime=False'], 'files': [{'path': filename, 'before': sha(BASE / filename), 'after': sha(STAGE / filename)} for filename in FILES]})
    progress('默认名与姓名输入后菜单修复候选已生成', ['OnEnable仅将完整原版默认名レハト显示为雷哈特，自定义姓名逐字保留；确认按钮沿用原生保存路径。', '退出姓名输入时调用原生ShowMenuButton，原来的菜单状态/对白/选项可见性规则与后续Hide命令继续生效。', '仅修改两个既有方法并新增一个纯字符串助手，保留v2选项跳转修正和全部译文/字体/排版资源。', '继续原版/v2/v3静态指令对照；当前游戏仍运行时不写入测试副本。'])
if __name__ == '__main__':
    main()
