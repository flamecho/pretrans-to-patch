"""Enumerate visible fields and native UI geometry from saved final resources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
from pathlib import Path
import re
import sys
import UnityPy
from PIL import ImageFont
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS, schemas, tree_for, leaves
from plan_supplements import visible_json
from reflow_release import FONT
from prepare_release_text import path_get
from inspect_baseline import progress

def main():
    donors = schemas()
    geometry = json.loads((WORK / 'reports/consumer_geometry.json').read_text(encoding='utf-8'))
    bykey = {(r['bundle'], r['file'], r['id']): r for r in geometry}
    preserved = json.loads((WORK / 'reports/supplement_preserved.json').read_text(encoding='utf-8'))
    allowed = {(r['bundle'], r['file'], r['id'], tuple(r['path'])): r['reason'] for r in preserved}
    fields, kana, unchanged, width_review, parse = ([], [], [], [], [])
    for rel in RELS:
        stage = next((s for s in ('release_payload_v3', 'release_payload_v2', 'release_payload', 'final_text') if (WORK / s / rel).exists()))
        env = UnityPy.load(str(WORK / stage / rel))
        source = UnityPy.load(str(WORK / 'original' / rel))
        originals = {(o.assets_file.name, o.path_id): o for o in source.objects}
        for obj in env.objects:
            key = (rel, obj.assets_file.name, obj.path_id)
            original = originals[key[1], key[2]]
            rows = []
            if obj.type.name == 'TextAsset':
                try:
                    tree = json.loads(obj.read().m_Script, strict=False)
                    old = json.loads(original.read().m_Script, strict=False)
                except (ValueError, TypeError):
                    continue
                for path, text in leaves(tree):
                    if text and visible_json(obj.read().m_Name, path):
                        rows.append((path, text, path_get(old, path), obj.read().m_Name))
            elif obj.type.name == 'MonoBehaviour':
                try:
                    tree, old = (tree_for(obj, donors), tree_for(original, donors))
                except Exception:
                    continue
                for name in ('m_text', 'm_Text', 'pageTitle', 'initname', 'initnickname', 'playerdefaultname'):
                    text = tree.get(name)
                    if isinstance(text, str) and text:
                        rows.append(((name,), text, old.get(name, ''), 'component'))
            for path, text, old, asset in rows:
                row = {'bundle': rel, 'file': key[1], 'id': key[2], 'path': list(path), 'asset': asset, 'text': text, 'original': old, 'preserved_reason': allowed.get((*key, path))}
                fields.append(row)
                if re.search('[ぁ-ゖァ-ヺ]', text) and (not row['preserved_reason']):
                    if re.match('^\\d{2}_', asset):
                        row['preserved_reason'] = '官方人员/公司署名保留原文；职务、歌曲及角色标签已译'
                    else:
                        kana.append(row)
                if text == old and (not row['preserved_reason']) and re.search('[㐀-鿿]', text):
                    unchanged.append(row)
                if asset == 'component' and path in (('m_Text',), ('m_text',)) and (key in bykey):
                    geo = bykey[key]
                    rect = geo.get('rect', {})
                    dims = rect.get('m_SizeDelta', {})
                    anchors = rect.get('m_AnchorMin', {}) == rect.get('m_AnchorMax', {})
                    if not anchors or dims.get('x', 0) <= 0:
                        continue
                    size = tree.get('m_fontSize', tree.get('m_FontData', {}).get('m_FontSize', 0))
                    if not size:
                        continue
                    f = ImageFont.truetype(str(FONT), round(size))
                    clean = re.sub('<[^>]+>', '', text)
                    measured = max((f.getlength(line) for line in clean.splitlines()), default=0)
                    if measured > dims['x'] + 0.1:
                        width_review.append({**row, 'hierarchy': geo.get('hierarchy'), 'size': size, 'width': dims['x'], 'measured': measured, 'settings': {k: v for k, v in tree.items() if k.startswith('m_') and any((s in k.lower() for s in ('overflow', 'wrapp', 'autosiz')))}, 'font_data': tree.get('m_FontData')})
    result = {'fields': len(fields), 'asset_counts': dict(Counter((r['asset'] for r in fields))), 'unclassified_kana': kana, 'unchanged_han_review': unchanged, 'widget_width_review': width_review, 'runtime_tested': False}
    (WORK / 'reports/final_visible_surface_audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('fields', len(fields), 'unclassified kana', len(kana), 'unchanged Han', len(unchanged), 'widget width review', len(width_review))
    for r in kana:
        print('KANA', r['file'], r['id'], r['path'], repr(r['text'])[:200])
    for r in unchanged:
        print('HAN', r['file'], r['id'], r['path'], repr(r['text'])[:120])
    for r in width_review:
        print('WIDTH', r['file'], r['id'], r['size'], r['width'], round(r['measured'], 2), r['hierarchy'], repr(r['text'])[:160])
    progress(f'最终可见字段复盘{len(fields)}处：待分类假名{len(kana)}、同形汉字{len(unchanged)}、固定宽组件{len(width_review)}项进入末轮核对。')
if __name__ == '__main__':
    main()
