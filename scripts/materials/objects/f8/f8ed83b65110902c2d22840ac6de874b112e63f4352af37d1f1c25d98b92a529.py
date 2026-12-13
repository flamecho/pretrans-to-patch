"""Guarded final assembly, preserving old stages and all nontext objects."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict
import json
from pathlib import Path
import struct
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS, schemas, tree_for, literals
from inspect_baseline import progress
from prepare_release_text import NATIVE, path_get, path_set
OUT = WORK / 'final_text'

def emit(rel, data):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)

def main():
    assert not json.loads((WORK / 'reports/late_layout_review.json').read_text(encoding='utf-8'))
    plans = json.loads((WORK / 'reports/supplement_final_layout.json').read_text(encoding='utf-8'))
    changes = defaultdict(list)
    for row in plans:
        changes[row['bundle'], row['file'], row['id']].append(row)
    donors, applied = (schemas(), [])
    prior_rows = json.loads((WORK / 'reports/supplement_applied.json').read_text(encoding='utf-8'))
    prior_targets = {(r['bundle'], r['file'], r['id'], tuple(r['path'])): r['target'] for r in prior_rows}
    for rel in RELS:
        env = UnityPy.load(str(WORK / 'font_built' / rel))
        baseline = UnityPy.load(str(WORK / 'baseline' / rel))
        base = {(o.assets_file.name, o.path_id): o for o in baseline.objects}
        for obj in env.objects:
            key = (rel, obj.assets_file.name, obj.path_id)
            rows = changes.get(key, [])
            if not rows:
                continue
            old = base[key[1], key[2]]
            if rows[0]['kind'] == 'json':
                value = obj.read()
                tree = json.loads(value.m_Script, strict=False)
                before = json.loads(old.read().m_Script, strict=False)
            else:
                tree, before = (tree_for(obj, donors), tree_for(old, donors))
            for row in rows:
                assert path_get(before, row['path']) == row['current'], key
                current = path_get(tree, row['path'])
                prior = prior_targets.get((*key, tuple(row['path'])))
                allowed = [row['current'], row['target'], prior]
                assert current in allowed, (key, row['path'], current)
                path_set(tree, row['path'], row['target'])
                applied.append(row)
            if rows[0]['kind'] == 'json':
                value.m_Script = json.dumps(tree, ensure_ascii=False, separators=(',', ':'))
                value.save()
            else:
                obj.save_typetree(tree, nodes=obj.serialized_type.nodes or donors[obj.serialized_type.script_id.hex()])
        emit(rel, next(iter(env.files.values())).save(packer='lz4'))
        progress(f'最终补译与软换行已合入：{rel}，逐字段核对原值，无关对象保留。')
    rel = 'Data/Managed/Metadata/global-metadata.dat'
    original = (WORK / 'baseline' / rel).read_bytes()
    values = [NATIVE.get(v, v) for v in literals(original)]
    output, pool = (bytearray(original), bytearray())
    table = struct.unpack_from('<I', original, 8)[0]
    for i, value in enumerate(values):
        raw = value.encode('utf-8')
        struct.pack_into('<II', output, table + i * 8, len(raw), len(pool))
        pool.extend(raw)
    offset = len(output) + 3 & ~3
    output.extend(bytes(offset - len(output)))
    output.extend(pool)
    struct.pack_into('<II', output, 16, offset, len(pool))
    assert literals(output) == values
    emit(rel, bytes(output))
    for name in ('scenario00', 'scenario01'):
        rel = 'Data/StreamingAssets/scenario/' + name
        emit(rel, (WORK / 'reflowed_v4' / rel).read_bytes())
    (WORK / 'reports/supplement_applied_final.json').write_text(json.dumps(applied, ensure_ascii=False, indent=2), encoding='utf-8')
    ledger = json.loads((WORK / 'reports/native_supplements_applied.json').read_text(encoding='utf-8'))
    for row in ledger:
        row['target'] = NATIVE[row['source']]
    (WORK / 'reports/native_supplements_applied_final.json').write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'最终文字阶段完成：{len(applied)}资源字段、{len(ledger)}原生常量，7项资源齐备；开始覆盖集和字体末检。')
if __name__ == '__main__':
    main()
