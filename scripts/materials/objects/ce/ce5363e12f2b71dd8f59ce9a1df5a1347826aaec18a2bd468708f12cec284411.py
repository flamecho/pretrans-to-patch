# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read typed Naninovel resources in the PC Samurai Love Ballad release."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path
CONFIG = 'Assets/NaninovelData/Resources/Naninovel/Configuration/'
DISPLAY = {'CMsg', 'AddChoice', 'PrintText'}

def compact(data):
    result = {}
    for k, v in data.items():
        if isinstance(v, dict) and 'hasValue' in v:
            if not v['hasValue']:
                result[k] = {'hasValue': 0}
            else:
                result[k] = {'hasValue': 1, 'value': v['value']}
                dynamic = v.get('dynamicValue', {})
                if dynamic.get('ValueText') or dynamic.get('Expressions'):
                    result[k]['dynamicValue'] = {k: dynamic[k] for k in ('ValueText', 'Expressions')}
        else:
            result[k] = v
    return result

def commands(tree):
    refs = {r['rid']: r for r in tree['references']['RefIds']}
    assert len(refs) == len(tree['references']['RefIds'])
    previous = -1
    for line in tree['lines']:
        item = refs[line['rid']]
        kind, data = (item['type']['class'], item['data'])
        index = data['lineIndex']
        assert index > previous
        previous = index
        if kind == 'CommandScriptLine':
            c = refs[data['command']['rid']]
            yield (index, c['type']['class'], c['data'])
        elif kind in ('LabelScriptLine', 'EmptyScriptLine', 'CommentScriptLine'):
            yield (index, kind, data)
        else:
            raise ValueError('Unsupported line type ' + kind)

def unpack(data, output, index=None):
    import UnityPy
    directory = data / 'StreamingAssets/aa/StandaloneWindows'
    bundles = sorted(directory.glob('*.bundle'))
    if index:
        listing = json.loads(index.read_text(encoding='utf-8'))
        assert {r['bundle'] for r in listing} == {p.name for p in bundles}
    else:
        listing = []
        for i, p in enumerate(bundles):
            env = UnityPy.load(str(p))
            listing.append({'bundle': p.name, 'paths': list(env.container)})
            if i % 200 == 0:
                print('index', i, len(bundles), flush=True)
    scripts = {}
    tables = {}
    counts = collections.Counter()
    sources = []
    other = []
    versions = set()
    relevant = [r for r in listing if any(('/Scripts/' in p or '/Static/' in p or p.startswith(CONFIG) or p.endswith('.unity') for p in r['paths']))]
    for i, row in enumerate(relevant):
        path = directory / row['bundle']
        raw = path.read_bytes()
        if raw.startswith(b'UnityFS\x00'):
            versions.add(raw[12:].split(b'\x00', 2)[1].decode('ascii'))
        sources.append({'file': path.name, 'sha256': hashlib.sha256(raw).hexdigest()})
        env = UnityPy.load(str(path))
        for f in env.files.values():
            if getattr(f, 'unity_version', ''):
                versions.add(f.unity_version)
        for p, ptr in env.container.items():
            if '/Scripts/' in p:
                t = ptr.read_typetree()
                assert p.rsplit('/', 1)[-1] == t['m_Name'] + '.nani' and t['m_Name'] not in scripts
                events = []
                refs = t['references']['RefIds']
                for line, kind, d in commands(t):
                    counts[kind] += 1
                    if kind in DISPLAY or kind in ('Goto', 'Stop', 'CEnd', 'LabelScriptLine', 'CommentScriptLine'):
                        events.append({'line': line, 'kind': kind, 'data': compact(d)})
                    else:
                        strings = {k: v for k, v in d.items() if isinstance(v, dict) and v.get('hasValue') and isinstance(v.get('value'), str) and re.search('[ぁ-ヿ一-鿿]', v['value'])}
                        if strings:
                            other.append({'script': t['m_Name'], 'line': line, 'kind': kind, 'fields': strings})
                assert sum((r['type']['class'] in DISPLAY for r in refs)) == sum((e['kind'] in DISPLAY for e in events))
                scripts[t['m_Name']] = {'path': p, 'events': events, 'display_refs': sum((r['type']['class'] in DISPLAY for r in refs))}
            elif '/Static/' in p or p.startswith(CONFIG):
                assert p not in tables
                tables[p] = ptr.read_typetree()
        if any((p.endswith('.unity') for p in row['paths'])):
            for o in env.objects:
                if o.type.name == 'MonoBehaviour':
                    try:
                        t = o.read_typetree()
                    except Exception:
                        continue
                    if any((re.search('summar|charaName|episodeSummary|stageSetting|letter|default.*name', k, re.I) for k in t)):
                        tables[row['bundle'] + ':' + str(o.path_id)] = t
        if i % 20 == 0:
            print('resources', i, len(relevant), flush=True)
    scene_objects = []
    for path in sorted(data.glob('sharedassets*.assets')) + [data / 'resources.assets']:
        env = UnityPy.load(str(path))
        for o in env.objects:
            if o.type.name not in ('MonoBehaviour', 'TextAsset'):
                continue
            try:
                t = o.read_typetree()
            except Exception as ex:
                scene_objects.append({'file': path.name, 'id': o.path_id, 'error': str(ex), 'raw_size': len(o.get_raw_data())})
                continue
            scene_objects.append({'file': path.name, 'id': o.path_id, 'data': t})
        sources.append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    try:
        from _lib.samurai_native import read_tables
    except ImportError:
        from samurai_native import read_tables
    native = read_tables(data.parent)
    for path in [data.parent / 'GameAssembly.dll', data / 'il2cpp_data/Metadata/global-metadata.dat']:
        sources.append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    cache = {'scripts': scripts, 'tables': tables, 'scene_objects': scene_objects, 'sources': sources, 'native': native, 'versions': sorted(versions), 'source_counts': dict(counts), 'other_command_text': other, 'catalog_sha256': hashlib.sha256((data / 'StreamingAssets/aa/catalog.bin').read_bytes()).hexdigest()}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(cache, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'scripts': len(scripts), 'tables': len(tables), 'scene_objects': len(scene_objects), 'versions': sorted(versions), 'counts': dict(counts), 'other_text': len(other)}, ensure_ascii=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, help='samurailoveballad_Data directory')
    parser.add_argument('output', type=Path, help='Temporary parsed JSON cache')
    parser.add_argument('--index', type=Path, help='Existing full bundle index, when available')
    args = parser.parse_args()
    unpack(args.data, args.output, args.index)
if __name__ == '__main__':
    main()
