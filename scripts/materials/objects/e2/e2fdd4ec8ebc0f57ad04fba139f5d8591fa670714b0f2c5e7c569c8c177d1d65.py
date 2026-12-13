raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import sys
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
entries = []
for source in ('psarc/Media/resources.assets', 'dec/Media/globalgamemanagers', 'dec/Media/globalgamemanagers.assets'):
    env = UnityPy.load(str(WORK / source))
    for key, obj in env.container.items():
        entries.append({'resource': key, 'path_id': obj.path_id, 'type': obj.type.name})
    for obj in env.objects:
        if obj.type.name in {'ResourceManager', 'AssetBundle'}:
            tree = obj.read_typetree()
            save(WORK / f'resource_manager_{obj.path_id}.json', tree)
            for key, value in tree['m_Container']:
                entries.append({'resource': key, **value})
            save(WORK / 'resource_externals.json', [{'index': i + 1, 'path': x.path} for i, x in enumerate(obj.assets_file.externals)])
            print('Resource map', source, obj.type.name, obj.path_id, flush=True)
save(WORK / 'resource_container.json', entries)
print('containers', len(entries), flush=True)
for item in entries[:12]:
    print(item, flush=True)
for item in entries:
    if any((k in item['resource'].lower() for k in ('setting', 'font', 'textbo', 'dialog', 'nameentry', 'tyb_a02_000_0'))):
        print(item, flush=True)
full = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
strings = []
native_types = []
for typ in full:
    for method in typ['methods']:
        instructions = method['instructions'] or []
        if isinstance(instructions, dict):
            instructions = [instructions]
        method['instructions'] = instructions
        for instruction in instructions:
            if instruction['op'] == 'ldstr':
                strings.append({'type': typ['type'], 'method': method['name'], 'token': method['token'], **instruction})
    if any((k.lower() in typ['type'].lower() for k in ('filemanager', 'objectloader', 'wordscene', 'namecommand', 'textparser', 'font', 'pspdef', 'setting', 'configscene', 'label', 'textloader', 'mobilephone'))):
        native_types.append(typ)
save(WORK / 'managed_ldstr.json', strings)
save(WORK / 'managed_text_consumers.json', native_types)
log(f'显示载体继续盘点：Unity Resource路径{len(entries)}个，已保存路径→对象ID映射；托管代码ldstr常量{len(strings)}处，按实际调用区分文字和内部资源/控制键。')
