"""Resolve every bundle MonoBehaviour script and its exact serialized tree."""
from pathlib import Path
import collections, hashlib, json, struct, sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
from scan_bundle_metadata import Bundle, parse_metadata
from source_inventory import open_effective
from UnityPy.streams import EndianBinaryReader
from UnityPy.files.SerializedFile import SerializedFile
from UnityPy.helpers import TypeTreeHelper
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from UnityPy.helpers.UnityVersion import UnityVersion
from UnityPy.enums import ClassIDType

def main():
    entries = [json.loads(l) for l in (HERE / 'bundle_inventory.jsonl').read_text('utf8').splitlines()]
    relevant = [r for r in entries if any((o['type'] in ('MonoBehaviour', 'MonoScript') for s in r['serialized'] for o in s['objects']))]
    files = {n: (o, s) for n, o, s in json.loads((ROOT / 'effective_files.json').read_text('utf8'))}
    _, effective, *_ = open_effective()
    contracts = []
    script_classes = []
    nodes = []
    relations = []
    for row in relevant:
        offset, size = files[row['path']]
        b = Bundle(effective, row['path'], offset, size)
        for node, record in zip((n for n in b.members if n['flags'] & 4), row['serialized']):
            raw = b.unpacked(node['offset'], node['size'])
            sf = SerializedFile(EndianBinaryReader(raw), name=node['path'])
            for o in sf.objects.values():
                if o.type.name == 'MonoScript':
                    ms = o.read()
                    script_classes.append(dict(bundle=row['path'], member=node['path'], pid=o.path_id, name=ms.m_ClassName, namespace=ms.m_Namespace, assembly=ms.m_AssemblyName))
                elif o.type.name == 'MonoBehaviour':
                    tree = o.serialized_type.node
                    assert tree is not None
                    tree_nodes = [{k: v for k, v in n.to_dict().items() if k != 'm_Children'} for n in tree.traverse()]
                    signature = json.dumps(tree_nodes, ensure_ascii=False, sort_keys=True)
                    th = hashlib.sha256(signature.encode()).hexdigest()
                    if th not in [n['sha256'] for n in nodes]:
                        nodes.append(dict(sha256=th, nodes=tree_nodes))
                    obj = o.read_typetree()
                    strings = []

                    def walk(v, path=''):
                        if isinstance(v, str):
                            strings.append((path, v))
                        elif isinstance(v, dict):
                            for k, x in v.items():
                                walk(x, path + '.' + k)
                        elif isinstance(v, list):
                            for j, x in enumerate(v):
                                walk(x, path + f'[{j}]')
                    walk(obj)
                    contracts.append(dict(bundle=row['path'], member=node['path'], pid=o.path_id, name=obj.get('m_Name'), script=obj.get('m_Script'), typetree_sha256=th, field_names=list(obj), serialized_bytes=o.byte_size, strings=strings, data_sha256=hashlib.sha256(o.get_raw_data()).hexdigest()))
                    script = obj['m_Script']
                    fid = script['m_FileID']
                    assert fid > 0
                    relations.append(dict(bundle=row['path'], pid=o.path_id, script_pid=script['m_PathID'], external=sf.externals[fid - 1].path))
        print('resolved', Path(row['path']).name, flush=True)
    result = dict(bundles_with_monobehaviour_or_scripts=len(relevant), monobehaviours_resolved=len(contracts), scripts=script_classes, tree_schemas=nodes, relations=relations, objects=contracts)
    (HERE / 'resolved_monos.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('SCHEMAS', [(x['sha256'], [(n.get('m_Type'), n.get('m_Name')) for n in x['nodes']]) for x in nodes])
    print('SCRIPT', script_classes)
    print('strings', collections.Counter((p for o in contracts for p, v in o['strings'])))
if __name__ == '__main__':
    main()
