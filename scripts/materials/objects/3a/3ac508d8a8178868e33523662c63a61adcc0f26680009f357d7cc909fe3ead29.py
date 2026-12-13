"""Read complete UI trees, native literals and font stream contracts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
sys.path.insert(0, str(WORK / 'dependencies'))
from inspect_baseline import progress
RELS = ('Data/data.unity3d', 'Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd', 'Data/StreamingAssets/ui/uiobj00')
KANA = re.compile('[ぁ-ゖァ-ヺ]')

def key(obj):
    return (obj.assets_file.name, obj.path_id)

def schemas():
    donors = {}
    for rel in RELS[1:]:
        env = UnityPy.load(str(WORK / 'original' / rel))
        for obj in env.objects:
            if obj.type.name == 'MonoBehaviour' and obj.serialized_type.nodes:
                donors[obj.serialized_type.script_id.hex()] = obj.serialized_type.nodes
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    gen = TypeTreeGenerator('2019.4.26f1')
    gen.load_local_dll_folder(str(WORK / 'native/dump/DummyDll'))
    attempted = set()
    for rel in RELS:
        env = UnityPy.load(str(WORK / 'original' / rel))
        objects = {key(obj): obj for obj in env.objects}
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            guid = obj.serialized_type.script_id.hex()
            if guid in attempted:
                continue
            attempted.add(guid)
            file_id, path_id = struct.unpack_from('<iq', obj.get_raw_data(), 16)
            owner = obj.assets_file.name if file_id == 0 else Path(obj.assets_file.externals[file_id - 1].name).name
            script = objects.get((owner, path_id))
            if script is None:
                continue
            t = script.read_typetree()
            fullname = '.'.join(filter(None, (t['m_Namespace'], t['m_ClassName'])))
            try:
                donors[guid] = gen.get_nodes_up(t['m_AssemblyName'], fullname)
            except Exception:
                pass
    return donors

def tree_for(obj, donors):
    nodes = obj.serialized_type.nodes
    if obj.type.name == 'MonoBehaviour':
        nodes = nodes or donors.get(obj.serialized_type.script_id.hex())
        try:
            return obj.read_typetree(nodes=nodes)
        except Exception:
            other = donors.get(obj.serialized_type.script_id.hex())
            if other is not None and other is not nodes:
                return obj.read_typetree(nodes=other)
            raise
    return obj.read_typetree(nodes=nodes)

def leaves(value, path=()):
    if isinstance(value, str):
        yield (path, value)
    elif isinstance(value, list):
        for i, sub in enumerate(value):
            yield from leaves(sub, path + (i,))
    elif isinstance(value, dict):
        for name, sub in value.items():
            yield from leaves(sub, path + (name,))

def literals(payload):
    sanity, version, off, size, dataoff, datasize = struct.unpack_from('<6I', payload)
    assert sanity == 4205910959 and version == 24 and (size % 8 == 0)
    result = []
    for i in range(size // 8):
        length, start = struct.unpack_from('<II', payload, off + i * 8)
        assert start + length <= datasize
        result.append(payload[dataoff + start:dataoff + start + length].decode('utf-8'))
    return result

def main():
    donors = schemas()
    all_texts, fonts, failed, geometry, json_kana = ([], [], [], [], [])
    for rel in RELS:
        env = UnityPy.load(str(WORK / 'baseline' / rel))
        objects = {key(o): o for o in env.objects}
        trees = {}
        for obj in env.objects:
            if obj.type.name in ('MonoBehaviour', 'GameObject', 'RectTransform', 'Transform', 'MonoScript', 'Font', 'Texture2D'):
                try:
                    trees[key(obj)] = tree_for(obj, donors)
                except Exception as error:
                    if obj.type.name == 'MonoBehaviour':
                        failed.append({'bundle': rel, 'file': key(obj)[0], 'id': key(obj)[1], 'bytes': len(obj.get_raw_data()), 'script_guid': obj.serialized_type.script_id.hex(), 'error': str(error)[:150]})

        def resolve(obj, ref):
            if not isinstance(ref, dict) or not ref.get('m_PathID'):
                return None
            owner = obj.assets_file.name
            if ref.get('m_FileID'):
                owner = Path(obj.assets_file.externals[ref['m_FileID'] - 1].name).name
            return (owner, ref['m_PathID'])

        def path_of(obj):
            tree = trees.get(key(obj), {})
            go_key = resolve(obj, tree.get('m_GameObject'))
            if not go_key:
                return ''
            chain, visited = ([], set())
            while go_key and go_key not in visited:
                visited.add(go_key)
                go = trees.get(go_key, {})
                chain.append(go.get('m_Name', '?'))
                transform = None
                for component in go.get('m_Component', []):
                    ref = resolve(objects[go_key], component.get('component'))
                    if objects.get(ref) and objects[ref].type.name in ('Transform', 'RectTransform'):
                        transform = objects[ref]
                        break
                parent = resolve(transform, trees.get(key(transform), {}).get('m_Father')) if transform else None
                go_key = resolve(objects[parent], trees.get(parent, {}).get('m_GameObject')) if parent in objects else None
            return '/'.join(reversed(chain))
        for obj in env.objects:
            t = trees.get(key(obj), {})
            identity = {'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id}
            if obj.type.name == 'MonoBehaviour':
                for path, value in leaves(t):
                    if KANA.search(value) and path not in (('m_Name',),):
                        all_texts.append({**identity, 'path': path, 'text': value, 'hierarchy': path_of(obj)})
                if 'm_text' in t or 'm_Text' in t:
                    go = trees.get(resolve(obj, t.get('m_GameObject')), {})
                    rect = {}
                    for component in go.get('m_Component', []):
                        ref = resolve(objects[resolve(obj, t.get('m_GameObject'))], component.get('component'))
                        if objects.get(ref) and objects[ref].type.name == 'RectTransform':
                            rect = trees.get(ref, {})
                    geometry.append({**identity, 'hierarchy': path_of(obj), 'rect': rect, 'tree': t})
                if 'm_CharacterTable' in t:
                    atlas_key = resolve(obj, t['m_AtlasTextures'][0])
                    texture = trees.get(atlas_key, {})
                    fonts.append({**identity, 'kind': 'sdf', 'name': t.get('m_Name'), 'face': t.get('m_FaceInfo'), 'characters': len(t['m_CharacterTable']), 'atlas_key': atlas_key, 'texture': {k: v for k, v in texture.items() if k != 'image data' and (not isinstance(v, bytes))}})
            elif obj.type.name == 'Font':
                fonts.append({**identity, 'kind': 'dynamic', 'name': t.get('m_Name'), 'settings': {k: v for k, v in t.items() if k not in ('m_FontData', 'm_CharacterRects', 'm_KerningValues')}})
            elif obj.type.name == 'TextAsset':
                asset = obj.read()
                try:
                    parsed = json.loads(asset.m_Script)
                except (ValueError, TypeError):
                    continue
                for path, text in leaves(parsed):
                    if KANA.search(text):
                        json_kana.append({**identity, 'name': asset.m_Name, 'path': path, 'text': text})
        progress(f'已重查{rel}的全部可读树、文本组件、层级、字体与流引用；未写入资源。')
    meta = WORK / 'baseline/Data/Managed/Metadata/global-metadata.dat'
    original = literals((WORK / 'original/Data/Managed/Metadata/global-metadata.dat').read_bytes())
    current = literals(meta.read_bytes())
    assert len(current) == len(original)
    native = [{'index': i, 'source': a, 'current': b, 'changed': a != b} for i, (a, b) in enumerate(zip(original, current)) if KANA.search(a) or KANA.search(b) or a in ('結衣', '草薙', 'ユイ')]
    for name, value in (('remaining_tree_kana.json', all_texts), ('remaining_json_kana.json', json_kana), ('native_literal_audit.json', native), ('consumer_geometry.json', geometry), ('font_stream_contracts.json', fonts), ('remaining_parse_failures.json', failed)):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'tree_kana': len(all_texts), 'json_kana': len(json_kana), 'native_kana': len(native), 'native_unchanged': sum((not x['changed'] for x in native)), 'failed': len(failed), 'widgets': len(geometry), 'fonts': len(fonts)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
