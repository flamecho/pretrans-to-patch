"""Typed native font consumers, outlines, source cells and text inventory."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import re
import sqlite3
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
from UnityPy.helpers import TypeTreeHelper
from project import *
TypeTreeHelper.read_typetree_boost = None

class AlignedGenerator(TypeTreeGenerator):

    def get_nodes_up(self, assembly, fullname):
        nodes = super().get_nodes_up(assembly, fullname)
        for n in nodes.traverse():
            if n.m_Name == 'm_Enabled':
                n.m_MetaFlag |= 16384
        return nodes

def framework(path):
    env = UnityPy.load(str(path))
    gen = AlignedGenerator('2021.3.31f1')
    for dll in (WORK / 'native/DummyDll').glob('*.dll'):
        gen.load_dll(dll.read_bytes())
    env.typetree_generator = gen
    return env

def strings(value, trail=''):
    if isinstance(value, str):
        yield (trail, value)
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, trail + '/' + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, trail + '/' + str(index))

def main():
    result = {}
    for label, root in [('original', WORK / 'original'), ('baseline', WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs')]:
        env = framework(root / 'Data/data.unity3d')
        consumers, effects, typed, failures = ([], [], [], [])
        for obj in env.objects:
            if obj.type.name not in ('MonoBehaviour', 'MonoScript', 'Material', 'Font'):
                continue
            try:
                d = obj.read_typetree()
            except Exception as ex:
                failures.append({'file': obj.assets_file.name, 'id': obj.path_id, 'type': obj.type.name, 'error': str(ex)})
                continue
            record = {'file': obj.assets_file.name, 'id': obj.path_id, 'type': obj.type.name, 'tree': d}
            if obj.type.name == 'MonoBehaviour' and d.get('m_GameObject', {}).get('m_PathID'):
                record['gameobject'] = obj.read().m_GameObject.read().m_Name
            if 'm_FontData' in d and isinstance(d['m_FontData'], dict):
                assert 0 <= d['m_Script']['m_FileID'] < 10, record
                consumers.append(record)
            if 'm_EffectColor' in d:
                effects.append(record)
            if obj.type.name == 'Material' or 'm_Text' in d or 'Text_Message' == record.get('gameobject'):
                typed.append(record)
        bundle = UnityPy.load(str(root / 'Data/StreamingAssets/ab_switch/data'))
        table_records = []
        for obj in bundle.objects:
            d = obj.read_typetree()
            if obj.type.name == 'MonoBehaviour':
                table_records.append({'id': obj.path_id, 'tree': d})
        result[label] = {'font_consumers': consumers, 'effects': effects, 'selected_objects': typed, 'tables': table_records, 'parse_failures': failures}
        print(label, 'font consumers', len(consumers), 'effects', len(effects), 'parse failures', len(failures), flush=True)
    dbpath, = (WORK / 'database').glob('*.sqlite')
    with sqlite3.connect(dbpath.resolve().as_uri() + '?mode=ro', uri=True) as db:
        result['database'] = {'schema': db.execute("select name,sql from sqlite_master where type='table'").fetchall(), 'rows': db.execute('select count(*) from artificialtrans').fetchone()[0], 'sample': db.execute('select * from artificialtrans limit 3').fetchall()}
    save(WORK / 'typed_resources.json', result)
    compact = {label: {'font_sizes': dict(Counter((str(r['tree']['m_FontData']) for r in result[label]['font_consumers']))), 'effects': result[label]['effects'], 'body': [r for r in result[label]['font_consumers'] if r.get('gameobject') == 'Text_Message'], 'parse_failures': result[label]['parse_failures']} for label in ('original', 'baseline')}
    save(REPORT / '字体消费者与样式.json', compact)
    progress('已读取原版与现有补丁的实际字体消费者、描边组件、正文框及界面表；正在核对原图集采样方向与字体候选。')
if __name__ == '__main__':
    main()
