"""Guarded text supplements and native same-index literals; no game install."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
from collections import Counter, defaultdict
import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS, schemas, tree_for, literals
from inspect_baseline import progress
STAGE = WORK / 'frozen_v2'
NATIVE = _ptp_config.value('native_32d426334c')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def emit(relative, payload):
    path = STAGE / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != payload:
        raise FileExistsError(path)
    path.write_bytes(payload)

def path_get(tree, path):
    for field in path:
        tree = tree[field]
    return tree

def path_set(tree, path, value):
    for field in path[:-1]:
        tree = tree[field]
    tree[path[-1]] = value

def main():
    plans = json.loads((WORK / 'reports/supplement_field_plan.json').read_text(encoding='utf-8'))
    donors = schemas()
    edits = defaultdict(list)
    for row in plans:
        edits[row['bundle'], row['file'], row['id']].append(row)
    text_ledger, changed_objects, type_restored = ([], [], [])
    for rel in RELS:
        env = UnityPy.load(str(WORK / 'baseline' / rel))
        original = UnityPy.load(str(WORK / 'original' / rel))
        orig = {(o.assets_file.name, o.path_id): o for o in original.objects}
        for obj in env.objects:
            rows = edits.get((rel, obj.assets_file.name, obj.path_id), [])
            if not rows:
                continue
            if rows[0]['kind'] == 'json':
                asset = obj.read()
                tree = json.loads(asset.m_Script)
                for row in rows:
                    assert path_get(tree, row['path']) == row['current']
                    path_set(tree, row['path'], row['target'])
                asset.m_Script = json.dumps(tree, ensure_ascii=False, separators=(',', ':'))
                asset.save()
            else:
                tree = tree_for(obj, donors)
                for row in rows:
                    assert path_get(tree, row['path']) == row['current']
                    path_set(tree, row['path'], row['target'])
                nodes = obj.serialized_type.nodes or donors[obj.serialized_type.script_id.hex()]
                try:
                    obj.save_typetree(tree, nodes=nodes)
                except Exception:
                    obj.save_typetree(tree, nodes=donors[obj.serialized_type.script_id.hex()])
            text_ledger.extend(rows)
            changed_objects.append([rel, obj.assets_file.name, obj.path_id])
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            try:
                current = tree_for(obj, donors)
                source = tree_for(orig[obj.assets_file.name, obj.path_id], donors)
            except Exception:
                continue
            if 'm_text' not in current and 'm_Text' not in current:
                continue
            fields = ('m_fontSize', 'm_fontSizeBase', 'm_fontStyle', 'm_fontWeight', 'm_enableAutoSizing', 'm_fontSizeMin', 'm_fontSizeMax', 'm_characterSpacing', 'm_wordSpacing', 'm_lineSpacing', 'm_paragraphSpacing', 'm_margin', 'm_FontData')
            dirty = False
            for field in fields:
                if field not in source or field not in current:
                    continue
                if current[field] != source[field]:
                    type_restored.append({'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'field': field, 'before': current[field], 'after': source[field]})
                    current[field] = copy.deepcopy(source[field])
                    dirty = True
            if dirty:
                obj.save_typetree(current, nodes=obj.serialized_type.nodes or donors[obj.serialized_type.script_id.hex()])
                changed_objects.append([rel, obj.assets_file.name, obj.path_id])
        emit(rel, next(iter(env.files.values())).save(packer='lz4'))
        progress(f'已冻结补译资源：{rel}；使用逐字段前值断言，未安装。')
    rel = 'Data/Managed/Metadata/global-metadata.dat'
    before = (WORK / 'baseline' / rel).read_bytes()
    values = literals(before)
    refs = json.loads((WORK / 'reports/native_consumer_refs.json').read_text(encoding='utf-8'))
    reference_map = defaultdict(list)
    for method in refs:
        for hit in method['literals']:
            reference_map[hit['text']].append({'method': method['name'], 'at': hit['at']})
    native_ledger = []
    for i, text in enumerate(values):
        if text in NATIVE:
            native_ledger.append({'index': i, 'source': text, 'target': NATIVE[text], 'consumers': reference_map[text], 'provenance': '本模型直接补译；原生显示消费者/默认初始化白名单'})
            values[i] = NATIVE[text]
    assert set(NATIVE) <= {r['source'] for r in native_ledger}, set(NATIVE) - {r['source'] for r in native_ledger}
    output = bytearray(before)
    tableoff = struct.unpack_from('<I', before, 8)[0]
    pool = bytearray()
    for i, text in enumerate(values):
        encoded = text.encode('utf-8')
        struct.pack_into('<II', output, tableoff + i * 8, len(encoded), len(pool))
        pool.extend(encoded)
    offset = len(output) + 3 & ~3
    output.extend(bytes(offset - len(output)))
    output.extend(pool)
    struct.pack_into('<II', output, 16, offset, len(pool))
    assert literals(output) == values
    emit(rel, bytes(output))
    for name, value in [('supplement_applied.json', text_ledger), ('native_supplements_applied.json', native_ledger), ('typography_restored.json', type_restored), ('frozen_changed_objects.json', changed_objects)]:
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'补译正文冻结完成：资源字段{len(text_ledger)}处，原生常量{len(native_ledger)}项；字号样式恢复原版{len(type_restored)}字段。场景正文两项错字修订和换行将独立记录。')
if __name__ == '__main__':
    main()
