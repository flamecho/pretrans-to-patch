"""Bind visible VM literals to native roles and translation candidates."""
from collections import defaultdict, Counter
from pathlib import Path
import json
import re
import sqlite3
import sys
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
sys.path.insert(0, str(WORK))
from intake_grimmdc import progress, save

def norm(text):
    return re.sub('[\\s\\u3000]+', '', text)

def main():
    refs_by_offset = {row['offset']: row for row in json.loads((REPORT / 'remaining-vm-visible-candidates.json').read_text('utf8'))}
    donor_rows = [json.loads(line) for line in (REPORT / 'story-donor-candidates.jsonl').read_text('utf8').splitlines()]
    events = [json.loads(line) for line in (WORK / 'native-other-display-events.jsonl').read_text('utf8').splitlines()]
    message_rows = [json.loads(line) for line in (WORK / 'native-message-records.jsonl').read_text('utf8').splitlines()]
    speaker_audit = json.loads((REPORT / 'speaker-donor-prefix-audit.json').read_text('utf8'))
    speaker_map = {row['source']: row['target_prefixes'][0][0] for row in speaker_audit if row.get('target_prefixes')}
    speaker_map['\x07\x0c1'] = '\x07\x0c1'
    speaker_map['？？？'] = '？？？'
    by_selector = defaultdict(list)
    for row in donor_rows:
        by_selector[row['native_selector']['kind'], row['source']].append(row)
    exact, fuzzy = (defaultdict(list), defaultdict(list))
    database = next((WORK / 'donor').glob('*.sqlite'))
    with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as con:
        for source, machine in con.execute('SELECT source,machineTrans FROM artificialtrans'):
            target = json.loads(machine or '{}').get('rengong')
            if isinstance(target, str) and target.strip():
                exact[source].append(target)
                fuzzy[norm(source)].append(target)
    roles = defaultdict(list)
    for event in events:
        if event['kind'] == 'MALIE_NAME' and event.get('args'):
            role = 'speaker_name'
            for kind, value in event['args']:
                if kind == 'str':
                    roles[value].append({'role': role, 'source': event['text']})
        elif event['kind'] == 'tag' and event.get('text', '').startswith('<chapter name=') and event.get('args'):
            match = re.search("<chapter name='(.*?)'>", event['text'])
            if match:
                for kind, value in event['args']:
                    if kind == 'str':
                        roles[value].append({'role': 'chapter_title', 'source': match[1]})
                        refs_by_offset.setdefault(value, {'offset': value, 'text': match[1], 'pcs': []})['pcs'].append(event['pc'])
        elif event['kind'] == 'FrameLayer_SendMessage' and event.get('function') == 'maliescenario':
            args = event.get('args', [])
            if len(args) >= 3 and args[2] == ['int', 116] and (args[0][0] == 'str'):
                roles[args[0][1]].append({'role': 'choice', 'source': event['text']})
    refs = list(refs_by_offset.values())
    results = []
    unresolved = []
    conflicts = []
    counts = Counter()
    for ref in refs:
        offset, text = (ref['offset'], ref['text'])
        selectors = roles.get(offset, [])
        if selectors:
            selector_set = sorted({(item['role'], item['source']) for item in selectors})
            selected_targets = []
            for role, source in selector_set:
                if role == 'speaker_name':
                    target = speaker_map.get(source)
                    provenance = 'speaker prefix audit; dynamic-name control retained when applicable'
                elif role == 'choice' and source == '時間切れ':
                    target, provenance = ('时间到', 'direct context translation of timeout display; option identity unchanged')
                else:
                    donor_kind = {'chapter_title': 'script_chapter'}.get(role, role)
                    candidates = [candidate for row in by_selector[donor_kind, source] for candidate in row['candidates']]
                    targets = {candidate['translation'] for candidate in candidates}
                    if len(targets) == 1:
                        target = next(iter(targets))
                        provenance = 'supplied database rengong candidate, unproofread'
                    else:
                        db_candidates = exact.get(source) or fuzzy.get(norm(source), [])
                        db_targets = set(db_candidates)
                        if len(db_targets) == 1:
                            target = next(iter(db_targets))
                            provenance = 'supplied database rengong direct candidate, unproofread'
                        else:
                            target = None
                            provenance = 'needs contextual direct translation'
                selected_targets.append((target, role, source, provenance))
            resolved = {item[0] for item in selected_targets}
            if len(resolved) != 1 or None in resolved:
                conflicts.append({'offset': offset, 'text': text, 'selectors': selector_set, 'selected_targets': selected_targets})
                continue
            target = next(iter(resolved))
            role = '+'.join(sorted({item[1] for item in selected_targets}))
            source = ' | '.join(sorted({item[2] for item in selected_targets}))
            provenance = ' | '.join(sorted({item[3] for item in selected_targets}))
            row_result = {'offset': offset, 'source': source, 'role': role, 'original_vm_string': text, 'translation_candidate': target, 'provenance': provenance, 'references': ref['pcs']}
        else:
            db_candidates = exact.get(text) or fuzzy.get(norm(text), [])
            targets = set(db_candidates)
            target = next(iter(targets)) if len(targets) == 1 else None
            role = 'unclassified_visible_vm_literal'
            row_result = {'offset': offset, 'source': text, 'role': role, 'original_vm_string': text, 'translation_candidate': target, 'provenance': 'supplied database exact/whitespace candidate' if target else 'needs reference-role classification and direct translation', 'references': ref['pcs']}
        if not row_result['translation_candidate'] and row_result['role'] != 'unclassified_visible_vm_literal':
            unresolved.append(row_result)
        counts[row_result['role']] += 1
        results.append(row_result)
    out = WORK / 'vm-surface-translation-candidates.jsonl'
    out.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in results)), encoding='utf8')
    save(REPORT / 'vm-surface-candidate-summary.json', {'unique_vm_string_references': len(refs), 'classified_offsets': sum(map(len, roles.values())), 'role_counts': dict(counts), 'unresolved_count': len(unresolved), 'unresolved': unresolved, 'conflicts': conflicts, 'game_resource_modified': False, 'patch_built': False})
    progress(f'VM字串已按选项/章节/名札与其他引用角色分类，建立{len(results)}个引用项译文候选；待补齐直接补译和审阅同偏移冲突，原资源未改。')
    print(json.dumps({'vm_refs': len(refs), 'role_counts': dict(counts), 'unresolved': len(unresolved), 'conflicts': len(conflicts), 'output': str(out)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
