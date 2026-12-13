"""Inventory the original Kannagi assets without starting the game."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import UnityPy
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_84a807d6cf')

def strings(value, trail=''):
    if isinstance(value, str):
        yield (trail, value)
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f'{trail}/{key}')
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f'{trail}/{index}')

def main():
    inventory = {}
    for filename in ('data', 'data.unity3d', 'script'):
        env = UnityPy.load(str(WORK / filename))
        if filename == 'data.unity3d' and (WORK / 'native_dump/DummyDll').exists():
            from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
            gen = TypeTreeGenerator('2021.3.31f1')
            for dll in (WORK / 'native_dump/DummyDll').glob('*.dll'):
                gen.load_dll(dll.read_bytes())
            env.typetree_generator = gen
        print(filename, Counter((obj.type.name for obj in env.objects)))
        rows = []
        for obj in env.objects:
            if obj.type.name not in ('Font', 'TextAsset', 'MonoBehaviour', 'MonoScript', 'RectTransform'):
                continue
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if filename == 'script':
                continue
            if obj.type.name == 'Font':
                print('FONT', obj.path_id, {k: v for k, v in tree.items() if k not in ('m_CharacterRects', 'm_KerningValues')})
            if 'm_Text' in tree:
                go = obj.assets_file.objects[tree['m_GameObject']['m_PathID']].read_typetree()
                rects = []
                for component in go['m_Component']:
                    target = obj.assets_file.objects[component['component']['m_PathID']]
                    if target.type.name == 'RectTransform':
                        rects.append(target.read_typetree())
                print('UI', obj.assets_file.name, obj.path_id, go['m_Name'], repr(tree['m_Text']), tree.get('m_FontData'), [r['m_SizeDelta'] for r in rects])
            jp = [{'field': key, 'text': value} for key, value in strings(tree) if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', value)]
            if jp or obj.type.name == 'MonoScript' or 'm_Text' in tree:
                row = {'asset': obj.assets_file.name, 'path_id': obj.path_id, 'type': obj.type.name, 'tree': tree, 'jp': jp}
                if 'm_Text' in tree:
                    row['gameobject'] = go
                    row['rects'] = rects
                rows.append(row)
                if jp and filename == 'data':
                    print('DATA', obj.path_id, tree.get('m_Name'), len(jp))
        inventory[filename] = rows
    (WORK / 'repair_inventory.json').write_text(json.dumps(inventory, ensure_ascii=True, indent=2), encoding='utf-8')
    dbpath, = (WORK / 'db').glob('*.sqlite')
    with sqlite3.connect(dbpath.resolve().as_uri() + '?mode=ro', uri=True) as db:
        print('DB', db.execute('select count(*) from artificialtrans').fetchone())
        for needle in ('木南', '瑞希', '宋太', '東雲', '名前', 'セーブ'):
            rows = db.execute('select source,machineTrans,origin from artificialtrans where length(source)<80 and (source like ? or origin like ?) limit 8', ('%' + needle + '%', '%' + needle + '%')).fetchall()
            print('DB SAMPLE', needle, rows)
    print('inventory', WORK / 'repair_inventory.json')
if __name__ == '__main__':
    main()
