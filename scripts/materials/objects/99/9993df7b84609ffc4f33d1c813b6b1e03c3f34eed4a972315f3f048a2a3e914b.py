raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d8ac133a9e as _ptp_config
from project_common import *
from build_name_separator_fix import value_at, set_at
from copy import deepcopy
import shutil
import subprocess
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
BASE = ROOT / 'build/candidate-v12-name-separator/The_Hand_of_the_Crownbearer_Data'
STAGE = ROOT / 'build/candidate-v13-first-person/The_Hand_of_the_Crownbearer_Data'
REVISION = ANALYSIS / 'revision-first-person-20261207'
FILES = ['sharedassets0.assets', 'resources.assets', 'level0', 'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll']
LABELS = _ptp_config.value('labels_ceb7fc3017')

def main():
    assert not STAGE.exists()
    REVISION.mkdir(exist_ok=True)
    previous = load(ANALYSIS / 'revision-name-separator-20261207/release-artifact.v4.json')
    assert sha(previous['path']) == previous['sha256']
    STAGE.mkdir(parents=True)
    for filename in ('resources.assets', 'level0'):
        shutil.copy2(BASE / filename, STAGE / filename)
    nodes = load(EXTRACTION / 'scripts/_lib/utage_crown_nodes.json')['795']
    env = UnityPy.load(str(BASE / 'sharedassets0.assets'))
    obj = next((o for o in env.objects if o.path_id == 795))
    tree = obj.read_typetree(nodes=TypeTreeNode.from_list(nodes), check_read=True)
    edits = []
    choices = []

    def update(path, new, selector):
        old = value_at(tree, path)
        assert old != new
        set_at(tree, path, new)
        edits.append({'path': path, 'before': old, 'after': new, 'selector': selector})
    gi = next((i for i, g in enumerate(tree['settingList']) if g['name'].endswith(':SelectTbl{}')))
    grid = tree['settingList'][gi]
    header = grid['rows'][0]['strings']
    source = load(ANALYSIS / 'utage/object_795.json')
    source_grid = next((g for g in source['settingList'] if g['name'].endswith(':SelectTbl{}')))
    source_rows = {r['rowIndex']: dict(zip(header, r['strings'])) for r in source_grid['rows']}
    for ri, row in enumerate(grid['rows'][3:], 3):
        original = source_rows[row['rowIndex']]
        japanese = original.get('text')
        if japanese not in LABELS:
            continue
        ci = header.index('text')
        update(['settingList', gi, 'rows', ri, 'strings', ci], LABELS[japanese], original['Name'])
        choices.append({'key': original['Name'], 'row': row['rowIndex'], 'source_text': japanese, 'visible': LABELS[japanese], 'original_fields': original, 'internal_self_reference': original.get('av') or (japanese if original.get('fname') == 'ME' else None)})
    assert len(choices) == 9
    li = next((i for i, g in enumerate(tree['settingList']) if g['name'].endswith(':Localize')))
    for ri, row in enumerate(tree['settingList'][li]['rows'][1:], 1):
        if len(row['strings']) > 1 and row['strings'][0] in LABELS:
            japanese = row['strings'][0]
            visible = LABELS[japanese] if japanese.endswith('……') else '我'
            if row['strings'][1] != visible:
                update(['settingList', li, 'rows', ri, 'strings', 1], visible, 'Localize:' + japanese)
    for g in tree['settingList']:
        expected = sum((len(s.encode('utf-16-le')) // 2 for row in g['rows'] for s in row['strings']))
        if g['textLength'] != expected:
            gi_length = tree['settingList'].index(g)
            update(['settingList', gi_length, 'textLength'], expected, g['name'] + ':textLength')
    obj.save_typetree(tree, nodes=TypeTreeNode.from_list(nodes))
    (STAGE / 'sharedassets0.assets').write_bytes(next(iter(env.assets)).save())
    write(REVISION / 'resource-edits.v13.json', {'asset': 'sharedassets0.assets', 'path_id': 795, 'nodes': nodes, 'edits': edits})
    write(REVISION / 'first-person-choices.v13.json', choices)
    aliases = {key: LABELS[key] for key in ('僕の名前は……', '私の名前は……', '俺の名前は……')}
    aliases['私'] = '我'
    aliases['俺'] = '我'
    config = {'input': str(BASE / 'Managed'), 'output': str(STAGE / 'Managed'), 'alias_edits': aliases}
    write(REVISION / 'first-person-transform.v13.json', config)
    managed_cfg = load(ANALYSIS / 'revision-name-separator-20261207/managed-transform-config.v11.json')
    managed_cfg['aliases'].update(aliases)
    managed_cfg['output'] = str(STAGE / 'Managed')
    write(REVISION / 'managed-transform-config.v13.json', managed_cfg)
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    compiler = Path(_ptp_config.value('input_ae35c49dc6'))
    helper = helpers / 'PatchFirstPersonV13.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{helper}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(ROOT / 'PatchFirstPerson.cs')], check=True)
    subprocess.run([str(helper), 'build', str(REVISION / 'first-person-transform.v13.json')], check=True)
    source_verifier = (ANALYSIS / 'regression-name-menu-20261207/VerifyManagedV10.cs').read_text(encoding='utf-8')
    old = 'modified.Count!=(name=="Utage.dll"?4:9)||added.Count!=(name=="Utage.dll"?6:4)'
    new = 'modified.Count!=(name=="Utage.dll"?4:9)||added.Count!=(name=="Utage.dll"?7:4)'
    assert source_verifier.count(old) == 1
    verifier_source = REVISION / 'VerifyManagedV13.cs'
    verifier_source.write_text(source_verifier.replace(old, new), encoding='utf-8')
    verifier = helpers / 'VerifyManagedV13.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', '/main:VerifyManaged', f'/out:{verifier}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(verifier_source), str(ROOT / 'PatchManaged.cs')], check=True)
    write(REVISION / 'candidate-v13.json', {'baseline': str(BASE), 'stage': str(STAGE), 'runtime_tested': False, 'logical_choice_rows': 9, 'labels': LABELS, 'stored_values': {'僕': '僕', '私': '私', '俺': '俺'}, 'display_values': {'僕': '我', '私': '我', '俺': '我'}, 'files': [{'path': filename, 'before': sha(BASE / filename), 'after': sha(STAGE / filename)} for filename in FILES]})
    progress('三种自称候选已生成，内部值与显示值分离', ['按用户最新要求，开头、角色相关重复场景与标题设置共9个选项仅标注原文僕/私/俺；三种自称正文均显示为我。', '已修正默认选后赋值的ME例外：说明标签不会写入自称变量，开头显式av与标题默认值均保留僕/私/俺内部身份。', '只调整9个选项及显示映射、宏展开与选后赋值助手，保留原版菜单规则、默认名与姓名中点修正，继续独立验证。'])
if __name__ == '__main__':
    main()
