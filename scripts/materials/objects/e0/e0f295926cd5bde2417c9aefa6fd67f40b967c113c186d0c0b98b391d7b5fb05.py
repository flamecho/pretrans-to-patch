"""Collect display-only translations and the real dialogue component hierarchy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
from pathlib import Path
import re
from collections import Counter
import UnityPy
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_fbfc00e6db')
inventory = json.loads((WORK / 'repair_inventory.json').read_text('utf-8'))
display = []
for row in inventory['data']:
    tree = row['tree']
    name = tree.get('m_Name', '')
    for index, item in enumerate(tree.get('param', [])):
        fields = []
        if name.startswith('DataChapter') and name not in ('DataChapterLovePoint',):
            fields = ['data1', 'data2'] if name != 'DataChapterMain' else ['data1'] + [f'data{i}' for i in range(5, 13)]
        if name in ('DataSpecialBgm', 'DataSpecialMovie'):
            fields = ['data1']
        if name == 'DataSpecialOmake':
            fields = ['data2']
        if name == 'DataGlobalValue':
            key = item['data1']
            if key.startswith('ダイアログ・') or key.endswith('ルートテキスト') or key.startswith('チャプターエンド名') or (key in ('ADV・主人公苗字', 'ADV・主人公デフォルトネーム')):
                fields = ['data2']
        for field in fields:
            source = item.get(field, '')
            if source and re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', source):
                display.append({'object': name, 'path_id': row['path_id'], 'index': index, 'field': field, 'source': source})
(WORK / 'display_sources.json').write_text(json.dumps(display, ensure_ascii=False, indent=2), encoding='utf-8')
print('DISPLAY SOURCE', len(display), 'unique', len({r['source'] for r in display}))
for row in inventory['data']:
    if row['tree'].get('m_Name') == 'DataAdvChara':
        for item in row['tree']['param']:
            print('CHARA', {k: v for k, v in item.items() if v})
env = UnityPy.load(str(WORK / 'script'))
names = Counter()
commands = Counter()
for obj in env.objects:
    if obj.type.name != 'TextAsset':
        continue
    script = obj.read().m_Script
    for line in script.splitlines():
        if line.startswith('@talk'):
            match = re.search('(?:^|\\s)name=(.*?)(?=\\s+[A-Za-z_]+=\\s*|;|$)', line)
            if match:
                names[match[1].strip()] += 1
        if line.startswith('@'):
            commands[line.split()[0]] += 1
print('NAMES', len(names))
print(json.dumps(list(names), ensure_ascii=False))
(WORK / 'nameplate_sources.json').write_text(json.dumps(dict(names), ensure_ascii=False, indent=2), encoding='utf-8')
print('COMMANDS', commands)
framework = UnityPy.load(str(WORK / 'data.unity3d'))
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
gen = TypeTreeGenerator('2021.3.31f1')
for dll in (WORK / 'native_dump/DummyDll').glob('*.dll'):
    gen.load_dll(dll.read_bytes())
framework.typetree_generator = gen
body = next((o for o in framework.objects if o.assets_file.name == 'level7' and o.path_id == 739))
assets = body.assets_file

def parent_path(pid):
    parts = []
    while pid:
        obj = assets.objects[pid]
        t = obj.read_typetree()
        go = assets.objects[t['m_GameObject']['m_PathID']].read_typetree()
        parts.append((pid, go['m_Name'], t))
        pid = t['m_Father']['m_PathID']
    return parts
path = parent_path(476)
(WORK / 'dialogue_hierarchy.json').write_text(json.dumps(path, ensure_ascii=False, indent=2), encoding='utf-8')
for pid, name, t in path:
    print('PARENT', pid, name, {k: v for k, v in t.items() if k not in ('m_Children',)})
for pid in (740, 741):
    print('BODY COMPONENT', pid, assets.objects[pid].read_typetree())
print('UI', len([r for r in inventory['data.unity3d'] if 'm_Text' in r['tree']]))
flat = (WORK / 'main.flat').read_bytes()
cs = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
sections = []
for label, address, length in [('AdvFrame.SetText', 34133376, 256), ('uGuiRotateText.ModifyVertices', 34026704, 1632)]:
    sections.append(label)
    sections.extend((f'{x.address:x} {x.mnemonic} {x.op_str}' for x in cs.disasm(flat[address:address + length], address)))
(WORK / 'native_text_consumers.asm').write_text('\n'.join(sections), encoding='utf-8')
