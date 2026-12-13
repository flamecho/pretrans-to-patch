from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import collections
import gc
import hashlib
import io
import json
import re
import sys
from pathlib import Path
import UnityPy
WORK = Path(__file__).resolve().parent
SOURCE = Path(_ptp_config.value('input_8d06444025'))
KEYS = Path(_ptp_config.value('input_a7b220eda8'))
OUT_JSONL = WORK / 'ui_addressables_inventory.jsonl'
OUT_SUMMARY = WORK / 'ui_addressables_summary.json'
sys.path.insert(0, str(WORK))
import switch_source
JP = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff]')

def strings_in_tree(node, prefix=''):
    if isinstance(node, dict):
        for key, value in node.items():
            path = f'{prefix}.{key}' if prefix else str(key)
            yield from strings_in_tree(value, path)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from strings_in_tree(value, f'{prefix}[{index}]')
    elif isinstance(node, str) and node:
        yield (prefix, node)

def main():
    mounted = switch_source.views(SOURCE, KEYS, hash_program=False)
    _, _, view, files, meta = mounted['update']
    bundle_paths = sorted(((path, span) for path, span in files.items() if path.startswith('Data/StreamingAssets/aa/Switch/') and path.endswith('.bundle')))
    if not bundle_paths:
        raise RuntimeError('No effective Addressables bundles found in the selected update.')
    counters = collections.Counter()
    string_rows = []
    bundle_rows = []
    for index, (path, (offset, size)) in enumerate(bundle_paths, 1):
        raw = view.read(offset, size)
        if len(raw) != size:
            raise EOFError(f'Short read: {path} {len(raw)} != {size}')
        bundle = UnityPy.load(io.BytesIO(raw))
        type_counts = collections.Counter((obj.type.name for obj in bundle.objects))
        objects_with_text = 0
        assets = []
        for obj in bundle.objects:
            try:
                name = obj.peek_name() or ''
            except Exception:
                name = ''
            item = {'type': obj.type.name, 'path_id': obj.path_id, 'name': name}
            if obj.type.name == 'AssetBundle':
                try:
                    tree = obj.read_typetree()
                    item['container'] = [row[0] for row in tree.get('m_Container', [])]
                except Exception as exc:
                    item['container_error'] = str(exc)[:240]
            if obj.type.name == 'TextAsset':
                try:
                    data = obj.read()
                    text = getattr(data, 'script', '')
                    if isinstance(text, bytes):
                        try:
                            text = text.decode('utf-8-sig')
                        except UnicodeDecodeError:
                            text = text.decode('cp932', 'replace')
                    if isinstance(text, str) and text:
                        item['text_length'] = len(text)
                        if JP.search(text):
                            string_rows.append({'bundle': path, 'object_type': 'TextAsset', 'path_id': obj.path_id, 'asset_name': name, 'field': 'script', 'text': text})
                            objects_with_text += 1
                except Exception as exc:
                    item['text_error'] = str(exc)[:240]
            if obj.type.name in {'MonoBehaviour', 'ScriptableObject'}:
                try:
                    tree = obj.read_typetree()
                    hit_count = 0
                    for field, text in strings_in_tree(tree):
                        if JP.search(text):
                            string_rows.append({'bundle': path, 'object_type': obj.type.name, 'path_id': obj.path_id, 'asset_name': name, 'field': field, 'text': text})
                            hit_count += 1
                    if hit_count:
                        item['japanese_string_fields'] = hit_count
                        objects_with_text += 1
                except Exception as exc:
                    item['typetree_error'] = str(exc)[:240]
            assets.append(item)
        bundle_rows.append({'path': path, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest(), 'object_count': len(bundle.objects), 'types': dict(type_counts), 'objects_with_japanese_text': objects_with_text, 'objects': assets})
        counters.update(type_counts)
        if index % 5 == 0 or index == len(bundle_paths):
            print(f'scanned {index}/{len(bundle_paths)} bundles; text fields={len(string_rows)}', flush=True)
        del bundle, raw
        if index % 4 == 0:
            gc.collect()
            with OUT_JSONL.open('w', encoding='utf-8', newline='\n') as stream:
                for row in string_rows:
                    stream.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    with OUT_JSONL.open('w', encoding='utf-8', newline='\n') as stream:
        for row in string_rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    summary = {'schema': 'unity-addressables-ui-inventory-v1', 'source_group': 'update / effective RomFS / Title ID 01007FF023A0E800 / version 65536', 'update_ivfc_root': meta.get('ivfc_root'), 'bundle_count': len(bundle_rows), 'total_bundle_bytes': sum((x['bytes'] for x in bundle_rows)), 'root_object_type_totals': dict(counters), 'japanese_string_field_count': len(string_rows), 'bundles': bundle_rows, 'text_inventory': str(OUT_JSONL)}
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'bundles'}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
