"""Freeze v7 and repair only its internal choice fallback consumers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
import shutil
import subprocess
BASE = ROOT / 'build/candidate-v7/The_Hand_of_the_Crownbearer_Data'
STAGE = ROOT / 'build/candidate-v8-choice-fix/The_Hand_of_the_Crownbearer_Data'
REGRESSION = ANALYSIS / 'regression-choice-loading-20261207'
FILES = ['sharedassets0.assets', 'resources.assets', 'level0', 'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll']

def main():
    assert not STAGE.exists(), 'Keep existing candidates'
    frozen = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in frozen['analysis_sha256'].items()))
    source = load(ANALYSIS / 'utage/object_795.json')
    grids = {g['name'].split(':')[-1]: g for g in source['settingList']}
    grid = grids['SelectTbl{}']
    columns = grid['rows'][0]['strings']
    choices = {}
    for row in grid['rows'][3:]:
        if row['isEmpty'] or row['isCommentOut']:
            continue
        fields = dict(zip(columns, row['strings']))
        assert fields['Name'] not in choices
        choices[fields['Name']] = fields['text']
    names = {}
    config7 = load(ANALYSIS / 'managed-transform-config.v7.json')
    grid = grids['NameTbl{}']
    columns = grid['rows'][0]['strings']
    for row in grid['rows'][3:]:
        fields = dict(zip(columns, row['strings']))
        japanese = fields.get('chara')
        if not japanese:
            continue
        display = config7['aliases'].get(japanese, japanese)
        for old, new in sorted(config7['names'].items(), key=lambda p: -len(p[0])):
            if old != '声':
                display = display.replace(old, new)
        if display != japanese:
            assert display not in names or names[display] == japanese
            names[display] = japanese
    config = {'input': str(BASE / 'Managed/Assembly-CSharp.dll'), 'output': str(STAGE / 'Managed/Assembly-CSharp.dll'), 'sources': choices, 'dynamic_names': names}
    config_path = REGRESSION / 'choice-transform-config.v8.json'
    write(config_path, config)
    for filename in FILES:
        if filename == 'Managed/Assembly-CSharp.dll':
            continue
        target = STAGE / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BASE / filename, target)
        assert sha(target) == sha(BASE / filename)
    helper = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40/PatchChoiceFlowV8.exe'
    compiler = Path(_ptp_config.value('input_d472cab7e5'))
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{helper}', f"/reference:{helper.parent / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(ROOT / 'PatchChoiceFlow.cs')], check=True)
    subprocess.run([str(helper), str(config_path)], check=True)
    write(REGRESSION / 'candidate-v8.json', {'stage': str(STAGE), 'baseline': str(BASE), 'files': [{'path': filename, 'before': sha(BASE / filename), 'after': sha(STAGE / filename)} for filename in FILES], 'runtime_tested': False, 'unchanged_text_fonts_layout_resources': True})
    progress('选项跳转修复候选已生成', ['v8仅修改Assembly-CSharp.dll内EXSelect的默认目标和默认选后赋值两个取值点，按稳定选项键恢复原值。', '全部3449个源选项及动态角色姓名已纳入；四份其他补丁文件、正文、界面、字体和排版逐字节保留。', '继续独立IL检查和原版/故障版/修正版分支对照；未启动游戏。'])
if __name__ == '__main__':
    main()
