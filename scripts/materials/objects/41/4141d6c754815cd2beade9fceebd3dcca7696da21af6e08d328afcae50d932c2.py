"""Inventory compiled Japanese string literals and Unity display fields."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import sqlite3
import zipfile
import UnityPy
from kaleido_native_tables import extract_arrays, literals, memory_image
from sins_kaleido_assets import _addressable_bundle_map
from sins_kaleido_extract import text_tables
KANA = re.compile('[\u3040-ヿ]')
CJK = re.compile('[\u3040-ヿ㐀-鿿]')
EXTRACT = Path(_ptp_config.value('input_4e7b9270bf'))
RESOURCES = Path(_ptp_config.value('input_0a9d3311e2'))
WORK = Path(_ptp_config.value('input_3ae3e503d2'))

def database():
    location, = Path(_ptp_config.value('input_7b1d93762c')).glob('*KALEIDO*.zip')
    with zipfile.ZipFile(location) as archive:
        member, = [name for name in archive.namelist() if name.endswith('.sqlite')]
        with sqlite3.connect(':memory:') as db:
            db.deserialize(archive.read(member))
            return {key: json.loads(raw, strict=False)['rengong'] for key, raw in db.execute('select source,machineTrans from artificialtrans')}

def compiled():
    source = (EXTRACT / 'global-metadata.dat').read_bytes()
    strings = literals(source)
    native = (EXTRACT / 'main').read_bytes()
    mem = memory_image(native)
    arrays = {entry['pc']: entry for entry in extract_arrays(mem, strings)}
    stories = {pc for pc, table in text_tables(EXTRACT)}
    print('Build ID', native[64:96].hex(), 'literals', len(strings), 'story tables', len(stories))
    story_indices = {index for pc in stories for pos, index in arrays[pc]['values'].items() if pos % 3 == 1}
    arrays_path = WORK / 'native_other_arrays.txt'
    with arrays_path.open('w', encoding='utf-8') as output:
        for pc, array in arrays.items():
            if pc in stories or not any((CJK.search(strings[idx]) for idx in array['values'].values())):
                continue
            print(f"=== {pc:x} {array['size']} ===", file=output)
            for pos, idx in sorted(array['values'].items()):
                print(f'{pos}\t{idx}\t{strings[idx]!r}', file=output)
    with (WORK / 'native_nonstory.txt').open('w', encoding='utf-8') as output:
        for index, text in enumerate(strings):
            if index not in story_indices and CJK.search(text):
                print(f'{index}\t{text!r}', file=output)
    with (WORK / 'db_sample.txt').open('w', encoding='utf-8') as output:
        for source, target in list(database().items())[:250]:
            print(f'{source!r}\t{target!r}', file=output)

def leaves(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from leaves(value, (*path, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from leaves(value, (*path, index))
    elif isinstance(node, str) and node:
        yield (path, node)

def inventory():
    data = RESOURCES / 'source_assets' / 'Data'
    bundles = defaultdict(list)
    for key, names in _addressable_bundle_map((data / 'StreamingAssets/aa/catalog.bin').read_bytes()).items():
        for name in names:
            bundles[name].append(key)
    fonts = []
    visible = []
    error = Counter()
    classes = Counter()
    types = []
    consumers = []
    inputs = [*data.glob('*.assets'), *data.glob('level*'), *data.glob('globalgamemanagers'), *data.glob('StreamingAssets/aa/Switch/*.bundle')]
    inputs += [bundle for bundle in (RESOURCES / 'verified_addressables').glob('*.bundle') if not any((key.startswith('Scripts/') for key in bundles[bundle.name]))]
    for input_path in sorted(inputs):
        resource_name = input_path.name
        env = UnityPy.load(str(input_path))
        for obj in env.objects:
            cls = obj.type.name
            if cls not in ('MonoBehaviour', 'Font', 'TextAsset', 'RectTransform'):
                continue
            try:
                node = obj.read_typetree()
            except Exception:
                mono = obj.peek_name() if cls == 'MonoBehaviour' else None
                error[resource_name, cls, mono] += 1
                continue
            inputs_id = [resource_name, obj.assets_file.name, obj.path_id]
            label = node.get('m_Name', '')
            if 'm_CharacterTable' in node:
                textures = []
                for ptr in node['m_AtlasTextures']:
                    if ptr['m_FileID'] != 0 or not ptr['m_PathID']:
                        continue
                    tex = obj.assets_file.objects[ptr['m_PathID']].read_typetree()
                    textures.append({key: tex[key] for key in ('m_Name', 'm_Width', 'm_Height', 'm_TextureFormat', 'm_PlatformBlob', 'm_StreamData')})
                info = {key: node[key] for key in node if any((x in key for x in ('Atlas', 'FaceInfo', 'Fallback', 'SourceFont'))) and key not in ('m_AtlasTexture',)}
                fonts.append([*inputs_id, label, bundles[resource_name], info, textures, len(node['m_CharacterTable']), node['m_CharacterTable'][:2], node['m_GlyphTable'][:2]])
                continue
            if cls == 'Font':
                fonts.append([*inputs_id, label, bundles[resource_name], len(node['m_FontData']), len(node['m_CharacterRects'])])
                continue
            if cls == 'RectTransform':
                continue
            if 'm_fontAsset' in node or isinstance(node.get('m_FontData'), dict):
                go = obj.assets_file.objects.get(node.get('m_GameObject', {}).get('m_PathID'))
                name = go.peek_name() if go else ''
                consumers.append([*inputs_id, name, bundles[resource_name], {key: val for key, val in node.items() if any((x in key.lower() for x in ('font', 'wrap', 'overflow', 'margin', 'text', 'line')))}])
            classes[resource_name, cls, label, tuple(node)] += 1
            for path, text in leaves(node):
                if CJK.search(text) or (path[-1] in ('m_Text', 'm_text', 'm_Script') and len(text) < 500):
                    visible.append([*inputs_id, bundles[resource_name], label, path, text])
        types.append([resource_name, bundles[resource_name], Counter((obj.type.name for obj in env.objects))])
    for name, val in [('unity_fonts', fonts), ('unity_classes', [(list(key), val) for key, val in classes.items()]), ('unity_errors', [(key, count) for key, count in error.items()]), ('unity_consumers', consumers), ('unity_strings', visible), ('unity_types', types)]:
        (WORK / (name + '.json')).write_text(json.dumps(val, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Unity', len(inputs), 'files;', len(fonts), 'fonts;', len(visible), 'string fields;', sum(error.values()), 'tree errors')
if __name__ == '__main__':
    WORK.mkdir(exist_ok=True)
    compiled()
    inventory()
