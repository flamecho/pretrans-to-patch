"""Synchronize two pre-existing translated chapter lookup names with their reader."""
import _ptp_source_config_040fbff805 as _ptp_config
import UnityPy
from project import *
RELATIVE = 'Data/StreamingAssets/ab_switch/data'
CHANGES = _ptp_config.value('changes_700ce7ea36')

def main():
    source = WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs' / RELATIVE
    env = UnityPy.load(str(source))
    original = {o.path_id: o.get_raw_data() for o in env.objects}
    trees = {o.path_id: o.read_typetree() for o in env.objects}
    main_names = next((t['param'] for t in trees.values() if t.get('m_Name') == 'DataChapterMain'))
    expected_names = {r['data1'] for r in main_names}
    changed = []
    for obj in env.objects:
        d = trees[obj.path_id]
        if d.get('m_Name') != 'DataChapterLovePoint':
            continue
        for r in d['param']:
            if r['data1'] in CHANGES:
                before = r['data1']
                r['data1'] = CHANGES[before]
                changed.append({'table': d['m_Name'], 'index': r['Index'], 'field': 'data1', 'before': before, 'after': r['data1'], 'reason': 'Align native ContainsKey/get_Item with the already translated DataChapterMain name; affinity numbers unchanged'})
        assert {r['data1'] for r in d['param']} == expected_names
        obj.save_typetree(d)
    assert len(changed) == 2
    payload = next(iter(env.files.values())).save(packer='original')
    actual = UnityPy.load(payload)
    changed_ids = []
    for obj in actual.objects:
        d = obj.read_typetree()
        if d.get('m_Name') == 'DataChapterLovePoint':
            assert d == trees[obj.path_id]
            changed_ids.append(obj.path_id)
        else:
            assert obj.get_raw_data() == original[obj.path_id]
    target = WORK / 'stage/atmosphere/contents' / TITLE / 'romfs' / RELATIVE
    target.write_bytes(payload)
    report = {'source_sha256': file_sha(source), 'output_sha256': digest(payload), 'changes': changed, 'changed_object_ids': changed_ids, 'native_evidence': [str(REPORT / '原生界面证据/SceneChapter.SettingCharacter.asm'), str(REPORT / '原生界面证据/SceneChapter.SettingLovePoint.asm')], 'reader': 'SettingCharacter dictionary uses DataChapterMain.data1; SettingLovePoint probes the same dictionary with DataChapterLovePoint.data1', 'branch_flags_script_targets_and_affinity_numbers_unchanged': True, 'runtime_tested': False}
    save(WORK / 'data_audit.json', report)
    save(REPORT / '章节姓名关联修正.json', report)
    progress('修正旧补丁两处章节姓名关联：泽木/东云好感度表查找名与章节主表一致；原生ContainsKey/get_Item证据已归档，数值、标记和其他对象不变。')
if __name__ == '__main__':
    main()
