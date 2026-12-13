"""Read this build's Mono fields through corrected generated serialization trees."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d8ac133a9e as _ptp_config
from collections import Counter
from pathlib import Path
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
DEPS = Path(_ptp_config.value('input_556548929c'))
for name in ('cp313-win_amd64', 'py3-none-any'):
    sys.path.insert(0, str(DEPS / name))
sys.path.append(_ptp_config.value('input_e81b05e200'))
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from TypeTreeGeneratorAPI import TypeTreeGenerator
DATA = ROOT / 'source/The_Hand_of_the_Crownbearer_Data'

def main():
    generator = TypeTreeGenerator('6000.5.1f1')
    for dll in (DATA / 'Managed').glob('*.dll'):
        generator.load_dll(dll.read_bytes())
    inv = json.loads((ROOT / 'analysis/unity-inventory.json').read_text(encoding='utf-8'))
    scripts = {o['path_id']: o for f in inv if f['file'] == 'globalgamemanagers.assets' for o in f['objects'] if o['type'] == 'MonoScript'}
    node_cache = {}
    out = ROOT / 'analysis/components'
    out.mkdir(exist_ok=True)
    for filename in ('level0', 'resources.assets', 'sharedassets0.assets'):
        env = UnityPy.load(str(DATA / filename))
        report, failures = ([], [])
        gameobjects = {o.path_id: o.read_typetree() for o in env.objects if o.type.name == 'GameObject'}
        transforms = {o.path_id: o.read_typetree() for o in env.objects if o.type.name in ('RectTransform', 'Transform')}
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            raw = obj.get_raw_data()
            fid, pid = struct.unpack_from('<iq', raw, 16)
            script = scripts.get(pid) if fid == 1 else None
            assert script, (filename, obj.path_id, fid, pid)
            fullname = (script['namespace'] + '.' if script['namespace'] else '') + script['class_name']
            if fullname in ('Utage.AdvChapterData', 'Utage.AdvImportBook', 'Utage.AdvImportScenarios'):
                continue
            try:
                if fullname not in node_cache:
                    nodes = json.loads(generator.get_nodes_as_json(script['assembly'] + '.dll', fullname))
                    for i, node in enumerate(nodes):
                        if node['m_Name'] == 'm_Enabled':
                            node['m_MetaFlag'] |= 16384
                        if node['m_Type'] == 'string' and i + 1 < len(nodes) and (nodes[i + 1]['m_Type'] == 'Array') and (nodes[i + 1]['m_Level'] == node['m_Level'] + 1):
                            node['m_Type'] = 'vector'
                    node_cache[fullname] = nodes
                tree = obj.read_typetree(nodes=TypeTreeNode.from_list(node_cache[fullname]), check_read=True)
                report.append({'path_id': obj.path_id, 'class': fullname, 'tree': tree})
            except Exception as error:
                failures.append({'path_id': obj.path_id, 'class': fullname, 'error': str(error)})
        for kind, value in (('mono', report), ('failures', failures), ('gameobjects', gameobjects), ('transforms', transforms)):
            (out / f'{filename}.{kind}.json').write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        print(filename, 'parsed', len(report), 'failed', len(failures))
        for item in report:
            if item['class'] == 'TMPro.TMP_FontAsset':
                tree = item['tree']
                print('TMP FONT', item['path_id'], tree.get('m_Name'), 'fields', list(tree))
        if failures:
            print('FAILURE SAMPLE', failures[:3])
    (ROOT / 'analysis/component-nodes.json').write_text(json.dumps(node_cache, ensure_ascii=False), encoding='utf-8')
if __name__ == '__main__':
    main()
