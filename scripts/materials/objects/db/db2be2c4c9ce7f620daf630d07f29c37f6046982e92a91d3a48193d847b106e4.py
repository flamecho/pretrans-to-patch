from project_common import *
import shutil
import subprocess

FILES = ['sharedassets0.assets', 'resources.assets', 'level0',
         'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll']
BASE = ROOT / 'build/candidate-v8-choice-fix/The_Hand_of_the_Crownbearer_Data'
STAGE = ROOT / 'build/candidate-v10-default-name-fix/The_Hand_of_the_Crownbearer_Data'
REGRESSION = ANALYSIS / 'regression-name-menu-20261207'


def main():
    assert not STAGE.exists()
    previous = load(ANALYSIS / 'regression-choice-loading-20261207/release-artifact.v8.json')
    assert sha(previous['path']) == previous['sha256']
    for filename in FILES:
        if filename == 'Managed/Assembly-CSharp.dll':
            continue
        target = STAGE / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BASE / filename, target)
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    compiler = Path(r'INPUT_PATH')
    helper = helpers / 'PatchDefaultNameV10.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{helper}',
                    f'/reference:{helpers / "Mono.Cecil.dll"}', str(ROOT / 'PatchDefaultName.cs')], check=True)
    subprocess.run([str(helper), str(BASE / 'Managed/Assembly-CSharp.dll'),
                    str(STAGE / 'Managed/Assembly-CSharp.dll')], check=True)
    verify_source = (ROOT / 'VerifyNameMenu.cs').read_text(encoding='utf-8')
    verify_source = verify_source.replace('public static class VerifyNameMenu', 'public static class VerifyDefaultName')
    verify_source = verify_source.replace('(m.Name=="OnEnable"||m.Name=="jumpSet")', 'm.Name=="OnEnable"')
    verify_source = verify_source.replace('changed.Length!=2', 'changed.Length!=1').replace('a.Count-2', 'a.Count-1')
    verify_source = verify_source.replace('Name/menu scope verified; other v2 methods identical:',
                                          'Default-name scope verified; all other v2 methods identical:')
    verifier_cs = REGRESSION / 'VerifyDefaultName.cs'
    verifier_cs.write_text(verify_source, encoding='utf-8')
    exporter = helpers / 'VerifyDefaultNameV10.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{exporter}',
                    f'/reference:{helpers / "Mono.Cecil.dll"}', '/reference:System.Web.Extensions.dll',
                    str(verifier_cs)], check=True)
    subprocess.run([str(exporter), str(BASE / 'Managed/Assembly-CSharp.dll'),
                    str(STAGE / 'Managed/Assembly-CSharp.dll'), str(STAGE / 'Managed/Utage.dll'),
                    str(REGRESSION / 'actual-default-name-il.v10.json')], check=True)
    verify_source = (ANALYSIS / 'regression-choice-loading-20261207/VerifyManagedV8.cs').read_text(encoding='utf-8')
    old = 'modified.Count!=(name=="Utage.dll"?4:8)||added.Count!=(name=="Utage.dll"?6:3)'
    new = 'modified.Count!=(name=="Utage.dll"?4:9)||added.Count!=(name=="Utage.dll"?6:4)'
    assert verify_source.count(old) == 1
    verifier_cs = REGRESSION / 'VerifyManagedV10.cs'
    verifier_cs.write_text(verify_source.replace(old, new), encoding='utf-8')
    executable = helpers / 'VerifyManagedV10.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', '/main:VerifyManaged', f'/out:{executable}',
                    f'/reference:{helpers / "Mono.Cecil.dll"}', '/reference:System.Web.Extensions.dll',
                    str(verifier_cs), str(ROOT / 'PatchManaged.cs')], check=True)
    subprocess.run([str(executable), str(DATA / 'Managed'), str(STAGE / 'Managed'),
                    str(REGRESSION / 'managed-independent-verification.v10.json'),
                    str(ANALYSIS / 'managed-transform-config.v7.json')], check=True)
    write(REGRESSION / 'candidate-v10.json', {
        'baseline': str(BASE), 'stage': str(STAGE), 'runtime_tested': False,
        'superseded_unshipped_candidate': 'candidate-v9-name-menu-fix; menu early-restore change withdrawn',
        'menu_behavior': 'Original hiding interval and every menu method unchanged',
        'files': [{'path': filename, 'before': sha(BASE / filename), 'after': sha(STAGE / filename)}
                  for filename in FILES],
    })
    progress('确认菜单隐藏属于原版安排，改为仅修正默认名', [
        '原版Op第122行隐藏菜单，第480行才恢复；用户截图位于第176行，对应原版隐藏区间。',
        '撤下未交付v9的菜单提前恢复方案，v10从已交付v2重新构建，仅修改姓名输入OnEnable；菜单方法/脚本完全保留。',
        '完整默认名レハト映射为雷哈特，自定义姓名不变；继续实际DLL指令验证，不修改用户存档。',
    ])


if __name__ == '__main__':
    main()
