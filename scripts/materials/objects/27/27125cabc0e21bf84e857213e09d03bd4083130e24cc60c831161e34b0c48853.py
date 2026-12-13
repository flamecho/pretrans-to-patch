"""Map translated export rows back to exact Utage physical cells and macros."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from collections import Counter, defaultdict
import re
import sys
sys.path.insert(0, str(EXTRACTION / 'scripts/_lib'))
from crownbearer_text import clean
DEFAULTS = {'ME': '我', 'PlayerName': '雷哈特', 'PlayerName_1': '雷', 'PlayerName_2': '哈', 'PlayerName_3': '特'}
TAG = re.compile('<[^>]*>')

def source_rows():
    book = load(ANALYSIS / 'utage/object_796.json')
    result = {}
    for grid in book['importGridList']:
        sheet = grid['name'].split(':')[-1]
        header = grid['rows'][grid['headerRow']]['strings']
        entities = dict(zip(grid['entityIndexTbl'], [v['originalStrings'] for v in grid['entityDataList']]))
        for row in grid['rows'][grid['headerRow'] + 1:]:
            if not row['isEmpty'] and (not row['isCommentOut']):
                result[f"{sheet}:{row['rowIndex']}"] = dict(zip(header, entities.get(row['rowIndex'], row['strings'])))
    return result

def translated_body(row, source):
    text = row['candidate']
    name = source.get('Arg1', '') if not source.get('Command', '') else ''
    jp = source['Text']
    if name:
        match = re.match('([^「『（]*)[「『（]', text)
        if not match:
            raise ValueError('No translated nameplate boundary')
        translated_name = match[1]
        text = text[len(translated_name):]
        if not jp.startswith(('「', '『', '（')):
            if text[0] != '「' or text[-1] != '」':
                raise ValueError('Unpaired artificial dialogue quotes')
            text = text[1:-1]
    else:
        translated_name = ''
    return (text, translated_name)

def restore_macros(jp, target):
    """Restore only independently known default expansions; reject omissions."""
    required = Counter(re.findall('<param=([^>]+)>', jp))
    target = re.sub('<param=(\\w+)"([^"<>]+)"(\\.[^>]+)>', '<param=\\1[\\2]\\3>', target)
    existing = Counter(re.findall('<param=([^>]+)>', target))
    for name in ('PlayerName', 'PlayerName_1', 'PlayerName_2', 'PlayerName_3', 'ME'):
        count = required[name] - existing[name]
        if count <= 0:
            continue
        expanded = DEFAULTS[name]
        pieces = re.split('(<[^>]*>)', target)
        found = sum((p.count(expanded) for i, p in enumerate(pieces) if i % 2 == 0))
        if found < count:
            raise ValueError(f'Missing expanded macro {name}: {count} required, {found} candidates')
        remaining = count
        for i in range(0, len(pieces), 2):
            used = min(remaining, pieces[i].count(expanded))
            pieces[i] = pieces[i].replace(expanded, f'<param={name}>', used)
            remaining -= used
        target = ''.join(pieces)
    actual = Counter(re.findall('<param=([^>]+)>', target))
    if actual != required:
        raise ValueError(f'Macro contract mismatch {required} vs {actual}')
    return target

def main():
    physical = source_rows()
    candidates = load(ANALYSIS / 'translation-candidates.json')
    repairs = load(ROOT / 'story_wording_repairs.json')
    combined = load(ROOT / 'combined_story_repairs.json')
    prepared, pending = ([], [])
    names = defaultdict(Counter)
    for row in candidates:
        if row['kind'] not in ('body', 'body_variant', 'input_question'):
            continue
        sources = [physical[k] for k in row['sources']]
        if len(sources) != 1:
            if row['sources'][0] in combined:
                parts = combined[row['sources'][0]]
                assert len(parts) == len(sources)
                name_map = load(ANALYSIS / 'nameplate-candidates.json')
                for selector, original, target in zip(row['sources'], sources, parts):
                    target = restore_macros(original['Text'], target)
                    tags = lambda t: [a for a in TAG.findall(t) if not a.startswith(('<param=', '<ruby=')) and a != '</ruby>']
                    assert tags(original['Text']) == tags(target), selector
                    name = original.get('Arg1', '')
                    prepared.append({'selector': selector, 'source': original['Text'], 'target_wording': target, 'source_name': name, 'target_name': name_map.get(name, [[name]])[0][0], 'kind': 'body', 'database_ids': row['database_ids'], 'match': row['match'], 'page_control': original.get('PageCtrl', ''), 'window_type': original.get('WindowType', ''), 'provenance': 'Database wording manually separated at original physical continuation boundaries', 'context_review': 'Combined source fragments and macro/control spans reviewed'})
                continue
            pending.append({'line': row['line'], 'reason': 'combined_physical_rows', 'sources': row['sources'], 'jp_parts': [s['Text'] for s in sources], 'names': [s.get('Arg1', '') for s in sources], 'candidate': row['candidate']})
            continue
        original = sources[0]
        jp = original['Text']
        try:
            if row['sources'][0] in repairs:
                target = repairs[row['sources'][0]]
                name = re.match('([^「『（]*)[「『（]', row['candidate'])[1] if original.get('Arg1', '') else ''
            else:
                target, name = translated_body(row, original)
            target = restore_macros(jp, target)
            extras = [t for t in TAG.findall(jp) if not t.startswith(('<param=', '<ruby=')) and t != '</ruby>']
            target_extras = [t for t in TAG.findall(target) if not t.startswith('<param=')]
            if extras != target_extras:
                raise ValueError('Styled/ruby spans need semantic mapping')
            prepared.append({'selector': row['sources'][0], 'source': jp, 'target_wording': target, 'source_name': original.get('Arg1', '') if not original.get('Command', '') else '', 'target_name': name, 'kind': row['kind'], 'database_ids': row['database_ids'], 'match': row['match'], 'page_control': original.get('PageCtrl', ''), 'window_type': original.get('WindowType', ''), 'provenance': 'Provided unproofread database; physical-cell and macro contracts checked', 'annotation_policy': 'Japanese furigana omitted during wording translation; Chinese base retained. Speed/color controls handled separately.', 'context_review': 'Pending semantic anomaly review; not independent full proofreading'})
            if name:
                names[original.get('Arg1', '')][name] += 1
        except ValueError as error:
            pending.append({'line': row['line'], 'selector': row['sources'][0], 'reason': str(error), 'source': jp, 'source_name': original.get('Arg1', ''), 'candidate': row['candidate'], 'database_ids': row['database_ids']})
    by_selector = {}
    for item in prepared:
        key = item['selector']
        if key in by_selector:
            assert item['kind'] == 'body_variant', key
            continue
        by_selector[key] = item
    prepared = list(by_selector.values())
    write(ANALYSIS / 'story-cells.prepared.json', prepared)
    write(ANALYSIS / 'story-cells.pending.json', pending)
    write(ANALYSIS / 'nameplate-candidates.json', {k: v.most_common() for k, v in names.items()})
    report = {'prepared': len(prepared), 'pending': len(pending), 'pending_reasons': dict(Counter((r['reason'] for r in pending)))}
    write(ANALYSIS / 'story-preparation-report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
