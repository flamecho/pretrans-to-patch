"""Title-bound message geometry, frozen wording and semantic break planning."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
import re
from project import *
from inspect_fonts import adapter
from layout_rules import reflow_page, row_width, flatten, SOFT, HARD, CLOSE

def frame_contexts():
    _, scripts = adapter.load_scripts(WORK / 'original')
    result = {}
    evidence = []
    for name, (_, _, rows) in scripts.items():
        mode = 'normal'
        for ordinal, row in enumerate(rows):
            strings = [value for kind, value in row[4] if kind == 3]
            if row[1] == 30 and strings[:1] == ['PRG_EFFECT.SCR']:
                if len(strings) > 1 and strings[1] in ('WORD_CENTER_B', 'WORD_CENTER_R'):
                    mode = 'centered'
                elif len(strings) > 1 and strings[1] == 'WORD_LEFTUP':
                    mode = 'letter'
                elif len(strings) > 1 and strings[1] in ('WORD_CENTER_END', 'WORD_LEFTUP_END'):
                    mode = 'normal'
                evidence.append({'script': name, 'ordinal': ordinal, 'call': strings, 'mode': mode})
            if row[1] in (90, 252):
                result[name, ordinal] = mode
    save(WORK / 'frame-context-evidence.json', evidence)
    return result

def main():
    assert load(REPORT / '原生软换行CPU验证.json')['horizontal_advance'] == 37
    records = []
    supplements = {(r['script'], r['ordinal'], r['operand']): r for r in load(WORK / 'supplement-script-frozen.json')}
    with (WORK / 'text_inventory.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            key = (row['script'], row['ordinal'], row['operand'])
            if not row['changed'] and key not in supplements:
                continue
            if key in supplements:
                row['baseline'] = supplements[key]['translation']
                row['supplement_provenance'] = supplements[key]['provenance']
            records.append(row)
    contexts = frame_contexts()
    counts = Counter()
    problems = []
    review = []
    plans = []
    for row in records:
        frozen = row['baseline']
        text = frozen
        breaks = []
        if row['opcode'] in ('0x5a', '0xfc') and row['operand'] == 0:
            mode = contexts[row['script'], row['ordinal']]
            width = {'normal': 870, 'letter': 1254, 'centered': 1230}[mode]
            height = {'normal': 256, 'letter': 720, 'centered': 400}[mode]
            max_rows = 1 + (height - 38) // 41
            pages = []
            for page_number, page in enumerate(frozen.split(HARD)):
                counts['pages'] += 1
                counts['over_15_assessed'] += len(flatten(page)) > 15
                try:
                    flowed, cuts = reflow_page(page, width)
                except ValueError as error:
                    flowed, cuts = (page, [])
                    if re.fullmatch('哗啊{15,}。', flatten(page)) and all((row_width(v) <= width for v in page.split(SOFT))):
                        counts['prolonged_sound_source_breaks_retained'] += 1
                    else:
                        problems.append({'reason': str(error), 'script': row['script'], 'ordinal': row['ordinal'], 'page': page_number, 'text': page})
                prefix = ''
                while page[len(prefix):].startswith(SOFT):
                    prefix += SOFT
                flowed = prefix + flowed
                assert flatten(flowed) == flatten(page)
                lines = flowed.split(SOFT)
                if len(lines) > max_rows:
                    problems.append({'reason': 'height', 'script': row['script'], 'ordinal': row['ordinal'], 'page': page_number, 'text': flowed, 'limit': max_rows})
                for index, line in enumerate(lines):
                    if row_width(line) > width:
                        problems.append({'reason': 'width', 'script': row['script'], 'ordinal': row['ordinal'], 'page': page_number, 'line': line, 'width': row_width(line), 'limit': width})
                    clean = re.sub('@r|@0|\\\\[a-z]', '', line)
                    if index and clean and (clean[0] in CLOSE):
                        problems.append({'reason': 'leading punctuation', 'script': row['script'], 'ordinal': row['ordinal'], 'page': page_number, 'text': flowed})
                for cut in cuts:
                    breaks.append({**cut, 'page': page_number})
                    counts[cut['tier']] += 1
                    if cut['tier'] in ('phrase candidate', 'special pause candidate'):
                        review.append({'script': row['script'], 'ordinal': row['ordinal'], 'page': page_number, 'source': row['source'], 'template': page, 'text': flowed, 'mode': mode, 'width': width, **cut})
                pages.append(flowed)
                counts['old_rows'] += len(page.split(SOFT))
                counts['new_rows'] += len(lines)
                counts['special_pages'] += mode != 'normal'
            text = HARD.join(pages)
            row['layout_frame'] = {'mode': mode, 'width': width, 'height': height, 'max_rows': max_rows}
        assert flatten(text) == flatten(frozen), row
        signature = lambda value: re.findall('%s|\\\\[a-mo-z]|@r|@0', value)
        assert signature(text) == signature(frozen) == signature(row['source']), row
        counts['changed_layout_fields'] += text != frozen
        plans.append({**row, 'template': frozen, 'text': text, 'breaks': breaks})
    save(WORK / 'layout-plan-draft.json', plans)
    save(WORK / 'layout-problems-draft.json', problems)
    save(WORK / 'layout-phrase-review.json', review)
    unique = {flatten(r['template']): r for r in review}
    save(WORK / 'layout-phrase-unique.json', list(unique.values()))
    save(REPORT / '软换行初排摘要.json', {'statistics': dict(counts), 'unique_phrase_pause_pages': len(unique), 'problems': problems, 'wording_unchanged': True, 'runtime_tested': False, 'native_geometry': str(REPORT / '原生软换行CPU验证.json'), 'dynamic_name_guard': 'conservative four fullwidth characters per %s; adjacent parameters stay atomic; not a proved input UI limit'})
    print('LAYOUT', dict(counts), 'review_pages', len(unique), 'problems', len(problems))
    for row in problems[:15]:
        print(json.dumps(row, ensure_ascii=False))
    progress(f"已评估{counts['pages']}页译文，软换行初排保持正文和控制码不变；{len(unique)}个独立短语或停顿页面待语义复核，宽高及禁则问题{len(problems)}处。")
if __name__ == '__main__':
    main()
