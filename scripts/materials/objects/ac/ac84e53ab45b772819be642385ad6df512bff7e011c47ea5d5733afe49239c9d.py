"""Review kanji-only fields too; kana absence is not translation coverage."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from collections import defaultdict
import copy
import json
from pathlib import Path
import re
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS, schemas, tree_for
from prepare_release_text import path_get, path_set
from inspect_baseline import progress
TERMS = dict((line.split('|', 1) for line in _ptp_config.value('text_data_1fc213a17a').strip().splitlines()))

def translate(text):
    if text in TERMS:
        return TERMS[text]
    if text == '現在移動速度\n0.5倍':
        return '当前移动速度\n0.5倍'
    if text.startswith('四択\n'):
        return text.replace('四択', '四选一')
    if re.fullmatch('`?[１２３４]章', text):
        return '第' + text.strip('`')[0].translate(str.maketrans('１２３４', '1234')) + '章'
    return text

def main():
    audit = json.loads((WORK / 'reports/final_visible_surface_audit.json').read_text(encoding='utf-8'))
    prior = json.loads((WORK / 'reports/supplement_applied_final.json').read_text(encoding='utf-8'))
    plan = [dict(r) for r in prior]
    lookup = {(r['bundle'], r['file'], r['id'], tuple(r['path'])): r for r in plan}
    changes, preserved = ([], [])
    for row in audit['unchanged_han_review']:
        target = translate(row['text'])
        if target == row['text']:
            preserved.append({**row, 'decision': '经逐个唯一文本复核：中文同形词、术语/专名、问答选项或原生输入字符，保持其含义与选项身份'})
            continue
        key = (row['bundle'], row['file'], row['id'], tuple(row['path']))
        assert key not in lookup
        entry = {'bundle': row['bundle'], 'file': row['file'], 'id': row['id'], 'kind': 'component' if row['asset'] == 'component' else 'json', 'asset': row['asset'], 'path': row['path'], 'source': row['original'], 'current': row['text'], 'target': target, 'provenance': '本模型直接补译汉字独立界面/标题/商品词；已检查用户译库无同源条目；同形词保留台账另列'}
        plan.append(entry)
        lookup[key] = entry
        changes.append({'selector': [*key[:3], list(key[3])], 'before': row['text'], 'after': target})
    for row in plan:
        if row['kind'] == 'component' and row['target'].startswith('示例文字'):
            changes.append({'selector': [row['bundle'], row['file'], row['id'], row['path']], 'before': row['target'], 'after': '示例'})
            row['target'] = '示例'
            row['provenance'] += '；原生运行前示例占位简化为两字，避免静态数字框溢出'
        if row['kind'] == 'component' and row['file'] == 'level30' and (row['id'] == 90) and (row['path'] == ['m_Text']):
            row['target'] = '续'
            row['provenance'] += '；原生130号/150宽标记缩写为续，表示后日谈分支，尺寸及样式保持'
    deltas = defaultdict(list)
    prior_lookup = {(r['bundle'], r['file'], r['id'], tuple(r['path'])): r['target'] for r in prior}
    for row in plan:
        key = (row['bundle'], row['file'], row['id'], tuple(row['path']))
        if row['target'] != prior_lookup.get(key, row['current']):
            deltas[key[:3]].append(row)
    donors = schemas()
    font_bindings, external_appends = ([], [])
    for rel in RELS:
        env = UnityPy.load(str(WORK / 'final_fonts' / rel))
        if rel == RELS[0]:
            font_obj = next((o for o in env.objects if o.assets_file.name == 'sharedassets0.assets' and o.path_id == 19))
            assert font_obj.type.name == 'Font'
            template = next((x for o in env.objects for x in o.assets_file.externals if Path(x.name).name == 'sharedassets0.assets'))
        for obj in env.objects:
            key = (rel, obj.assets_file.name, obj.path_id)
            rows = list(deltas.get(key, []))
            binding = None
            if rel == RELS[0] and obj.type.name == 'MonoBehaviour':
                try:
                    candidate = tree_for(obj, donors)
                except Exception:
                    candidate = {}
                font_data = candidate.get('m_FontData')
                ptr = font_data.get('m_Font') if isinstance(font_data, dict) else None
                if ptr and ptr.get('m_PathID') == 10102 and isinstance(candidate.get('m_Text'), str):
                    files = obj.assets_file.externals
                    owners = [Path(x.name).name for x in files]
                    assert owners[ptr['m_FileID'] - 1] == 'unity default resources'
                    if 'sharedassets0.assets' not in owners:
                        files.append(copy.deepcopy(template))
                        external_appends.append({'file': obj.assets_file.name, 'index': len(files), 'path': files[-1].path})
                        owners.append('sharedassets0.assets')
                    target = {'m_FileID': owners.index('sharedassets0.assets') + 1, 'm_PathID': 19}
                    binding = {'bundle': rel, 'file': key[1], 'id': key[2], 'kind': 'component', 'asset': 'component', 'path': ['m_FontData', 'm_Font'], 'source': dict(ptr), 'current': dict(ptr), 'target': target, 'provenance': '已逐组件追踪实际Arial默认字体引用；改接同包内用户批准的动态中文Font，字号/样式/其他字体字段保持'}
                    rows.append(binding)
                    plan.append(binding)
                    font_bindings.append(binding)
            if not rows:
                continue
            if rows[0]['kind'] == 'json':
                asset = obj.read()
                tree = json.loads(asset.m_Script, strict=False)
            else:
                tree = tree_for(obj, donors)
            for row in rows:
                prev = prior_lookup.get((*key, tuple(row['path'])), row['current'])
                assert path_get(tree, row['path']) == prev
                path_set(tree, row['path'], row['target'])
            if rows[0]['kind'] == 'json':
                asset.m_Script = json.dumps(tree, ensure_ascii=False, separators=(',', ':'))
                asset.save()
            else:
                obj.save_typetree(tree, nodes=obj.serialized_type.nodes or donors[obj.serialized_type.script_id.hex()])
        path = WORK / 'release_payload' / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise FileExistsError(path)
        path.write_bytes(next(iter(env.files.values())).save(packer='lz4'))
        progress(f'汉字独立界面/标题末检已保存：{rel}；原版字号样式保持。')
    for rel in ('Data/StreamingAssets/scenario/scenario00', 'Data/StreamingAssets/scenario/scenario01', 'Data/Managed/Metadata/global-metadata.dat'):
        path = WORK / 'release_payload' / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        assert not path.exists()
        path.write_bytes((WORK / 'final_text' / rel).read_bytes())
    for name, value in (('supplement_applied_release.json', plan), ('han_only_supplements.json', changes), ('han_same_form_preserved.json', preserved), ('default_font_bindings.json', {'bindings': font_bindings, 'external_appends': external_appends})):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'可见汉字独立字段复核完成：{len(changes)}项补译/占位校正，{len(preserved)}项中文同形词与专名逐项保留；最终字段台账{len(plan)}。')
if __name__ == '__main__':
    main()
