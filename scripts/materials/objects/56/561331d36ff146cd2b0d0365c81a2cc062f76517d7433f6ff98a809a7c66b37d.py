"""Plan guarded, field-specific supplements against the accepted old patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict, Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS, schemas, tree_for, leaves, literals
from audit_current_corpus import normalized
VISIBLE_JSON = {'dictionary': {'name', 'title', 'text', 'word', 'description', 'body'}, 'MythologyMonologue': {'name', 'title', 'text', 'body'}, 'bgmlist': {'title'}, 'songlist': {'title', 'chara'}, 'replaylist': {'title'}, 'garden': {'name'}, 'Master_Mu': {'Name'}, 'Master_FD': {'Name'}, 'BoxGardenJson_Mu': {'Event'}, 'BoxGardenJson_FD': {'Event'}}

def visible_json(name, path):
    field = str(path[-1])
    if name in VISIBLE_JSON:
        return field in VISIBLE_JSON[name]
    if name.startswith(('4choose', 'FD_4choose')) or name == 'FD_4choose':
        return field in ('lineA', 'lineB', 'lineC', 'Correct', 'wrongA', 'wrongB', 'wrongC')
    if name.startswith('マルコネ'):
        return field in ('name', 'title', 'description', 'presentTitle', 'presentDescription', 'itemName')
    if re.match('^\\d{2}_(?:apo|hades|tsukito|takeru|balder|loki|anubis|thoth|dio|akira|tors|melissa|egypt|greek|japan|north)_', name):
        return path[0] == 'text'
    return False

def main():
    from supplement_terms import translate, PRESERVE
    donors = schemas()
    exact, norm, reused = (defaultdict(set), defaultdict(set), defaultdict(set))
    with sqlite3.connect(next((WORK / 'database').glob('*.sqlite')).as_uri() + '?mode=ro', uri=True) as db:
        for rowid, source, origin, raw in db.execute('select id,source,origin,machineTrans from artificialtrans'):
            target = json.loads(raw or '{}').get('rengong')
            if not isinstance(target, str) or not target.strip():
                continue
            for value in (source, origin):
                if value:
                    exact[value].add((target, rowid))
                    norm[normalized(value)].add((target, rowid))
    fields = []
    for rel in RELS:
        source = UnityPy.load(str(WORK / 'original' / rel))
        baseline = UnityPy.load(str(WORK / 'baseline' / rel))
        old_objs = {(o.assets_file.name, o.path_id): o for o in source.objects}
        for obj in baseline.objects:
            if obj.type.name == 'MonoBehaviour':
                try:
                    tree = tree_for(obj, donors)
                    before = tree_for(old_objs[obj.assets_file.name, obj.path_id], donors)
                except Exception:
                    continue
                for field in ('m_text', 'm_Text', 'pageTitle', 'initname', 'initnickname', 'playerdefaultname'):
                    value = tree.get(field)
                    if isinstance(value, str) and value:
                        fields.append({'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'kind': 'component', 'path': [field], 'source': before.get(field, value), 'current': value})
            elif obj.type.name == 'TextAsset':
                asset = obj.read()
                try:
                    tree = json.loads(asset.m_Script, strict=False)
                    before = dict(leaves(json.loads(old_objs[obj.assets_file.name, obj.path_id].read().m_Script, strict=False)))
                except (ValueError, TypeError):
                    continue
                for path, text in leaves(tree):
                    if text and visible_json(asset.m_Name, path):
                        fields.append({'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'asset': asset.m_Name, 'kind': 'json', 'path': list(path), 'source': before.get(path, text), 'current': text})
    for row in fields:
        if row['source'] != row['current'] and (not re.search('[ぁ-ゖァ-ヺ]', row['current'])):
            reused[row['source']].add(row['current'])
    edits, missing, preserved = ([], [], [])
    for row in fields:
        source, current = (row['source'], row['current'])
        if source != current and (not re.search('[ぁ-ゖァ-ヺ]', current)):
            continue
        if not re.search('[A-Za-zぁ-ゖァ-ヺ\\u3400-\\u9fff]', current):
            continue
        if row.get('asset', '').startswith(('4choose', 'FD_4choose')) and row['path'][-1] in ('Correct', 'wrongA', 'wrongB', 'wrongC') and re.search('[ぁ-ゖァ-ヺ]', current):
            preserved.append({**row, 'reason': 'Japanese spelling/reading is the quiz answer itself; preserve distinct answer glyphs and correct-answer identity.'})
            continue
        if row['kind'] == 'component' and (re.fullmatch('[ぁ-ゖァ-ヺ]', current.strip()) or current.strip() in {'あいうえお', 'かきくけこ', 'さしすせそ', 'たちつてと', 'なにぬねの', 'はひふへほ', 'まみむめも', 'や\u3000ゆ\u3000よ', 'らりるれろ', 'わ\u3000を\u3000ん', 'アイウエオ', 'カキクケコ', 'サシスセソ', 'タチツテト', 'ナニヌネノ', 'ハヒフヘホ', 'マミムメモ', 'ヤ\u3000ユ\u3000ヨ', 'ラリルレロ', 'ワ\u3000ヲ\u3000ン', 'あいうえおあいうえおあいうえおあい'}):
            preserved.append({**row, 'reason': 'Native kana key/sample text; preserve input characters.'})
            continue
        if current in PRESERVE:
            preserved.append({**row, 'reason': PRESERVE.get(current, 'Native name-input kana keys; preserve characters rather than translate input glyphs.')})
            continue
        target = translate(current)
        provenance = '本模型直接补译（界面语境/术语）'
        is_credit = bool(re.match('^\\d{2}_(?:apo|hades|tsukito|takeru|balder|loki|anubis|thoth|dio|akira|tors|melissa|egypt|greek|japan|north)_', row.get('asset', '')) and row['path'][0] == 'text')
        if is_credit:
            from credit_terms import translate_credit
            target = translate_credit(current)
            provenance = '本模型直接补译结尾职务、角色、曲名；人员与公司署名保留官方原文'
            if target == current:
                preserved.append({**row, 'reason': 'Official credited personnel/company spelling; no translatable role/title in this block.'})
                continue
        if target is None:
            values = exact.get(source) or norm.get(normalized(source))
            if values and len({v[0] for v in values}) == 1:
                target = next(iter(values))[0]
                provenance = '用户提供SQLite rengong字段；候选上下文核对，行' + ','.join((str(v[1]) for v in sorted(values)))
            elif len(reused.get(source, ())) == 1:
                target = next(iter(reused[source]))
                provenance = '当前基准补丁同源可见字段复用'
        if target is None and row.get('asset') == 'MythologyMonologue' and (row['path'][-1] == 'text'):
            pieces = re.split('((?:\\r?\\n)[ \\t]*(?:\\r?\\n))', current)
            translated = []
            refs = []
            for i, piece in enumerate(pieces):
                if i % 2 or not piece.strip():
                    translated.append(piece)
                    continue
                values = exact.get(piece) or norm.get(normalized(piece))
                if values and len({v[0] for v in values}) == 1:
                    translated.append(next(iter(values))[0])
                    refs.extend((str(v[1]) for v in values))
                else:
                    break
            else:
                target = ''.join(translated)
                provenance = '用户SQLite rengong字段按原生空行段落匹配，行' + ','.join(refs)
        if target is None:
            if re.search('[ぁ-ゖァ-ヺ]', current) or (re.search('[A-Za-z]', current) and current.isupper() and (len(current) > 1)):
                missing.append(row)
        elif target != current:
            assert '\x00' not in target
            edits.append({**row, 'target': target, 'provenance': provenance})
    (WORK / 'reports/supplement_field_plan.json').write_text(json.dumps(edits, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'reports/supplement_missing.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'reports/supplement_preserved.json').write_text(json.dumps(preserved, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'fields': len(fields), 'planned': len(edits), 'missing': len(missing), 'preserved': len(preserved)}, ensure_ascii=False))
    unique = {}
    for row in missing:
        unique.setdefault(row['current'], (row.get('asset'), row['path']))
    for value, context in unique.items():
        print(repr(value)[:250], context)
if __name__ == '__main__':
    main()
