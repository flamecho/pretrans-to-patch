"""Freeze candidate translations and reviewed supplements before soft reflow."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W))
from inventory_text import tokenize, call_strings
from translation_definitions import canonical, UI, CHAPTER, NAMES, REPAIRS, ENGLISH_SUBTITLES
sys.stdout.reconfigure(encoding='utf-8')
TOKEN = re.compile('@Vs\\d+|@K|@I|主人公名前')

def clean(s):
    return s.replace('\r', '').replace('\n', '').replace('\t', '').strip()

def source_text(path):
    raw = path.read_bytes()
    return raw.decode('cp932' if path.name == 'easing.lua' else 'utf-8-sig')

def restore_macros(r):
    source = r['source_literal']
    if (r['member'], r['line']) in REPAIRS:
        out = REPAIRS[r['member'], r['line']]
        assert TOKEN.findall(out) == TOKEN.findall(source)
        return (out, 'conversation-model contextual repair')
    out = r['translation']
    if '\u200b' in out:
        assert r['member'] == 'script/game/tr_13_hiro_m.lua' and out.count('\u200b') == 2
        out = out.replace('\u200b', '')
    n = source.count('@Vs01') + source.count('主人公名前')
    if n or '@Vs00' in source:
        assert out.count('晶') == n and out.count('麻黄') == source.count('@Vs00'), (r['member'], r['line'])
    out = out.replace('麻黄', '@Vs00') if '@Vs00' in source else out
    name_tokens = re.findall('@Vs01|主人公名前', source)
    for token in name_tokens:
        out = out.replace('晶', token, 1)
    if '@I' in source:
        pieces = source.split('@I')
        ends = list(re.finditer('[。！？!?]+|…+(?:[。！？!?])?|―+|—+', out))
        source_prefix = ''
        indexes = []
        previous = 0
        source_ends = list(re.finditer('[。！？!?]+|…+(?:[。！？!?])?|―+|—+', source))
        for part in pieces[:-1]:
            source_prefix += part
            count = len(list(re.finditer('[。！？!?]+|…+(?:[。！？!?])?|―+|—+', source_prefix)))
            if len(ends) == len(source_ends) and count:
                at = ends[count - 1].end()
            else:
                fraction = len(TOKEN.sub('', source_prefix).replace('\r', '').replace('\n', '').replace('\t', '')) / max(1, len(TOKEN.sub('', source).replace('\r', '').replace('\n', '').replace('\t', '')))
                expect = fraction * len(out)
                choices = [m.end() for m in ends if m.end() >= previous]
                at = min(choices, key=lambda v: abs(v - expect)) if choices else len(out)
            indexes.append(at)
            previous = at
        for at in reversed(indexes):
            out = out[:at] + '@I' + out[at:]
    if '@K' in source:
        assert not re.search('@K[^\\s]*[^\\s@KI]', source[source.index('@K'):])
        out += '@K' * source.count('@K')
    assert TOKEN.findall(out) == TOKEN.findall(source), (r['member'], r['line'], TOKEN.findall(out), TOKEN.findall(source))
    return (out, 'supplied SQLite machineTrans.rengong; macros restored at source-typed anchors')

def main():
    inventory = json.loads((W / 'display_inventory.json').read_text('utf-8'))
    japanese = json.loads((W / 'japanese_literals.json').read_text('utf-8'))
    texts = {p.relative_to(W / 'source').as_posix(): source_text(p) for p in (W / 'source/script').rglob('*.lua')}
    ledger = []
    occupied = set()
    for r in inventory:
        if r['category'] not in ('dialogue', 'choice'):
            continue
        assert r['match'] in ('exact', 'whitespace-normalized')
        target, provenance = restore_macros(r)
        assert not re.search('[\u3040-ヿ]', TOKEN.sub('', target))
        member = r['member']
        text = texts[member]
        previous = text[:r['literal_start']]
        switches = list(re.finditer('FID_SCRIPT_LIB_(?:NOVEL_MSG_IN|NOVEL_MSG_OUT|ENV_INIT)_SCE', previous))
        novel = bool(switches and switches[-1][0] == 'FID_SCRIPT_LIB_NOVEL_MSG_IN_SCE')
        kind = 'novel' if novel else 'body'
        if r['category'] == 'choice':
            kind = 'choice_commander' if '_cm_' in member else 'choice'
        source_rows = len(r['source_literal'].replace('_r', '\n').strip().splitlines())
        row = dict(key=f"{member}:{r['literal_start']}", member=member, start=r['literal_start'], end=r['literal_end'], line=r['line'], call=r['call'], category=r['category'], layout=kind, source=r['source_literal'], source_display=r['display_source'], source_rows=source_rows, frozen_translation=target, controls=TOKEN.findall(r['source_literal']), provenance=provenance, donor_ids=r.get('database_ids', []), match=r['match'])
        ledger.append(row)
        occupied.add((member, r['literal_start']))
    unmapped = []
    for r in japanese:
        m = r['member']
        key = (m, r['start'])
        value = r['value']
        if key in occupied:
            continue
        target = None
        category = 'system'
        layout = 'ui'
        if m == 'script/chapter.lua':
            header = texts[m][max(0, r['start'] - 35):r['start']]
            match = re.search('trackText\\[(\\d+)\\]\\s*=\\s*$', header)
            if match:
                target = CHAPTER[int(match[1])]
                category = 'chapter_summary'
                layout = 'chapter'
        if target is None and canonical(value) in UI:
            target = UI[canonical(value)]
            if m.startswith('script/title/'):
                category = 'save_title'
                layout = 'save_title'
            elif m == 'script/movie.lua':
                category = 'movie_label'
                layout = 'movie_label'
            elif m == 'script/savedata.lua' and r['line'] > 2100:
                category = 'bonus_title'
                layout = 'bonus_title'
            elif m == 'script/option.lua':
                category = 'settings'
                layout = 'settings'
        if value == 'アキラ' and m in ('script/savedata.lua', 'script/name_entry.lua'):
            target = '晶'
            category = 'default_name'
            layout = 'name'
        if m == 'script/function.lua' and value in NAMES:
            pos = r['start']
            before = texts[m][:pos]
            if before.rfind('local charNameList = {') > before.rfind('local charList = {'):
                target = NAMES[value]
                category = 'dynamic_choice_name'
                layout = 'name'
        if target is not None:
            assert not re.search('[\u3040-ヿ]', target)
            ledger.append(dict(key=f"{m}:{r['start']}", member=m, start=r['start'], end=r['end'], line=r['line'], call='literal', category=category, layout=layout, source=value, source_display=clean(value), source_rows=len(value.strip().splitlines()), frozen_translation=target, controls=TOKEN.findall(value), provenance='conversation-model direct supplement', donor_ids=[], match='direct supplement'))
            occupied.add(key)
        elif r['direct_call_inventory'] and value in NAMES:
            pass
        elif '/special/' in m and value in NAMES:
            pass
        elif value in ('@Vs01', '@Vs00', '主人公名前', '姓', '名', '麻黄'):
            pass
        elif m == 'script/omake_function.lua' and value in NAMES:
            pass
        else:
            unmapped.append(r)
    import sqlite3
    dbpath = next((W / 'database').glob('*.sqlite'))
    db = sqlite3.connect('file:' + dbpath.as_posix() + '?mode=ro', uri=True)
    for m, text in texts.items():
        if not m.startswith('script/title/'):
            continue
        for t in tokenize(text):
            if t['kind'] != 'str' or not re.search('gVars\\.saveSubTitle\\s*=\\s*$', text[:t['start']]):
                continue
            value = t['value']
            if not value:
                continue
            candidates = [(i, json.loads(mt).get('rengong')) for i, mt in db.execute('select id,machineTrans from artificialtrans where source=?', (value,))]
            candidates = [(i, s) for i, s in candidates if isinstance(s, str) and s]
            assert len({s for i, s in candidates}) <= 1
            target = candidates[0][1] if candidates else ENGLISH_SUBTITLES[value]
            ledger.append(dict(key=f"{m}:{t['start']}", member=m, start=t['start'], end=t['end'], line=text.count('\n', 0, t['start']) + 1, call='literal', category='save_subtitle', layout='save_subtitle', source=value, source_display=value, source_rows=1, frozen_translation=target, controls=[], donor_ids=[i for i, s in candidates], match='exact' if candidates else 'direct supplement', provenance='supplied SQLite machineTrans.rengong' if candidates else 'conversation-model direct English subtitle supplement'))
    db.close()
    names = {r['source_literal'] for r in inventory if r['category'] == 'name'}
    assert names - set(NAMES) - {'@Vs01', '@Vs00'} == set()
    stable = json.dumps(ledger, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    result = dict(records=len(ledger), categories=dict(collections.Counter((r['category'] for r in ledger))), layouts=dict(collections.Counter((r['layout'] for r in ledger))), frozen_sha256=hashlib.sha256(stable).hexdigest(), macros=dict(collections.Counter((t for r in ledger for t in r['controls']))), unresolved_indirect=len(unmapped), font_approved=True, provenance_notice='Supplied archive identifies rengong as unproofread machine translation, not human proofreading.', runtime_tested=False)
    (W / 'translation_ledger_frozen.json').write_text(json.dumps(ledger, ensure_ascii=False, indent=2), 'utf-8')
    (W / 'translation_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    (W / 'indirect_remaining.json').write_text(json.dumps(unmapped, ensure_ascii=False, indent=2), 'utf-8')
    ir = [dict(key=r['key'], source=r['source'], translation=r['frozen_translation']) for r in ledger if '@I' in r['source']]
    (W / 'legacy_marker_review.json').write_text(json.dumps(ir, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps(result, ensure_ascii=False))
    for r in unmapped:
        print('REMAIN', r['member'], r['line'], repr(r['value']))
if __name__ == '__main__':
    main()
