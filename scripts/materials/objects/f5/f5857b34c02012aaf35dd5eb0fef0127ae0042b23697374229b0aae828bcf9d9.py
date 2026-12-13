"""Freeze wording independently of layout and supplement display-only table cells."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter, defaultdict
import re
import sqlite3
import json
import unicodedata
from project import *
from supplement_translations import CHAPTER_01, CHAPTER_02, HINTS, NATIVE, MUSIC
ACTORS = _ptp_config.value('actors_199b590d6a')

def normalized(value):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', value.replace('#n', '')))

def main():
    exact = defaultdict(set)
    norm = defaultdict(set)
    with sqlite3.connect(f"file:{(WORK / 'baseline/translation.sqlite').as_posix()}?mode=ro", uri=True) as db:
        for source, origin, payload in db.execute('select source,origin,machineTrans from artificialtrans'):
            translation = json.loads(payload or '{}').get('rengong')
            if translation:
                for key in {source, origin} - {None, ''}:
                    exact[key].add(translation)
                    norm[normalized(key)].add(translation)
    values = load(WORK / 'surface_discovery/gbnl_values.json')
    supplements = []
    edits = {}
    required = set()
    for item in values:
        file, row, col, text = (item['file'], item['row'], item['column'], item['text'])
        target = None
        if 'dbExChapter_01' in file and col in (48, 56):
            title, heading, body = CHAPTER_01[row]
            target = title if col == 48 else heading + '#n#n' + body
        elif 'dbExChapter_02' in file and col in (40, 48):
            title, heading, body = CHAPTER_02[row]
            target = title if col == 40 else heading + '#n#n' + body
        elif 'dbExMmsHint' in file and col == 8:
            header = '【提示】#n' if text.startswith('【ヒント】') else '#n'
            if '_02' in file:
                body = '似乎没有特别的要求。尽情地抚摸他吧！' if row == 0 else '这次抚摸没有时间限制，也没有目标。尽情抚摸，直到心满意足吧。'
            elif row <= 11:
                body = HINTS[row]
            elif row <= 15:
                body = HINTS[12]
            elif row <= 22:
                body = HINTS[row - 3]
            else:
                body = '似乎没有特别的要求。尽情地抚摸他吧！'
            target = header + body + '#n\u3000'
        elif 'dbLibMusic_01' in file and col == 16:
            target = MUSIC[text]
        elif 'dbExStatus' in file and col == 8:
            target = ACTORS[text]
        if target is None:
            continue
        candidates = exact.get(text, set()) or norm.get(normalized(text), set())
        origin = '当前模型按原文与本作语境直接补译；数据库无经确认的可用对应译文'
        if len(candidates) == 1:
            provided = next(iter(candidates))
            if normalized(provided) == normalized(target):
                target = provided
                origin = '译库rengong，规范化后与审核目标完全相同'
        assert not KANA.search(CONTROL.sub('', target)), (file, row, col, target)
        selector = f'{file}:{row}:{col}'
        edits[selector] = target
        supplements.append(dict(carrier='GBNL', file=file, row=row, column=col, source=text, target=target, origin=origin, candidate_count=len(candidates)))
        required.update(CONTROL.sub('', target))
    assert len(CHAPTER_01) == 14 and len(CHAPTER_02) == 37
    pages = load(WORK / 'baseline_audit/pages.json')
    frozen = []
    for page in pages:
        for version in page['versions']:
            text = version['baseline_text']
            assert '#n' not in text
            frozen.append({'archive': page['archive'], 'file': page['file'], 'kind': page['kind'], 'version': version['version'], 'fields': [p['field'] for p in version['pieces']], 'source': version['source'], 'text': text, 'sha256': sha(text.encode()), 'controls': CONTROL.findall(text)})
            required.update(CONTROL.sub('', text))
    from audit_beasts import PROFILE
    all_strings = load(WORK / 'baseline_audit/all_strings.json')
    name_fields = 0
    for r in all_strings:
        if r['opcode'] in {v['name'] for v in PROFILE.values()} or (r['file'] == 'SCRIPT/init/0_init.DAT' and r['opcode'] in (82696, 86016)):
            required.update(CONTROL.sub('', unmark(r['target'])))
            name_fields += 1
    for r in load(WORK / 'baseline_audit/tables.json'):
        if Path(r['file']).name not in ('strDebug.gstr', 'strTest.gstr'):
            assert not KANA.search(CONTROL.sub('', r['target'])), r
            required.update(CONTROL.sub('', r['target']))
    for offset, target in NATIVE.items():
        supplements.append({'carrier': 'native UTF-8', 'offset': offset, 'target': target, 'origin': '当前模型直接补译；本作保存/章节与好感度显示函数0x71CC0..0x71FEC有活动引用'})
        required.update(CONTROL.sub('', target))
    for r in values:
        if 'dbWordInput' in r['file']:
            required.update(r['text'])
    required.update('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz，。！？「」『』（）【】《》、；：…—―～·・%s')
    required = {c for c in required if ord(c) >= 32}
    save(WORK / 'text/frozen_pages.json', frozen)
    save(WORK / 'text/supplements.json', supplements)
    save(WORK / 'text/table_edits.json', edits)
    save(WORK / 'text/required_characters.json', {'characters': ''.join(sorted(required)), 'count': len(required), 'freeze_sha256': sha((WORK / 'text/frozen_pages.json').read_bytes()), 'name_fields_scanned': name_fields, 'supplements': len(supplements), 'runtime_tested': False})
    progress(f'已冻结{len(frozen)}组主/另支译文，核对名札与默认名{name_fields}字段；新增GBNL章节简介/抚摸提示/状态与音乐名称、原生保存信息共{len(supplements)}项。全体字体当前需覆盖{len(required)}字符。')
if __name__ == '__main__':
    main()
