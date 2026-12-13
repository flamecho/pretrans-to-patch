"""Bind contextual decisions to exact text and regenerate the field whitelist."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
sys.path.insert(0, str(WRAP))
from job import text_at
from audit_layout_current import expanded, visible
import plan_revision as semantic
OVERRIDES = _ptp_config.value('overrides_f75cd558b7')

def main():
    history = TASK / 'automatic_plan_before_review'
    assert not history.exists()
    history.mkdir()
    for name in ('planned_pages.jsonl', 'script_targets.json', 'layout_changes.json', 'planner_summary.json', 'pending_layout.json', 'short_review.json'):
        (history / name).write_bytes((TASK / name).read_bytes())
    font = read_font((TASK / 'fonts_final/advfont.ffu').read_bytes())
    maps = json.loads((TASK / 'source_field_maps.json').read_text('utf-8'))
    pages, changes, decisions, new_pauses, shorts = ([], [], [], [], [])
    targets = defaultdict(dict)
    maxima = Counter()
    counts = Counter()
    old = (WRAP / 'planned_pages.jsonl').open(encoding='utf-8')
    new = (TASK / 'planned_pages.jsonl').open(encoding='utf-8')
    for a, b in zip(old, new, strict=True):
        a, b = (json.loads(a), json.loads(b))
        assert (a['file'], a['group_index']) == (b['file'], b['group_index'])
        for vi, (av, bv) in enumerate(zip(a['variants'], b['variants'], strict=True)):
            selector = f"{a['file']}:{a['group_index']}:{vi}"
            if selector in OVERRIDES:
                lines = OVERRIDES[selector]
                assert len(bv['display_segments']) == 1 and ''.join(lines) == av['text']
                part = bv['display_segments'][0]
                count = part['source_field_count']
                values = [''] * (count - len(lines)) + lines if len(lines) <= count else lines[:count - 1] + ['#n'.join(lines[count - 1:])]
                part.update(lines=lines, field_values=values)
                bv.update(lines=lines, field_values=values)
                decisions.append({'selector': selector, 'exact_text': av['text'], 'lines': lines, 'reason': '保留被引语修饰的主体、连续呼名、整组省略号和完整词组，按自然分句复排。'})
            bv['widths'] = [max(measure(s, font), measure(s, font, True)) for s in bv['lines']]
            assert ''.join(bv['lines']) == av['text']
            assert ''.join((value.replace('#n', '') for value in bv['field_values'])) == av['text']
            assert [(part['text'], part['source_field_count']) for part in bv['display_segments']] == [(part['text'], part['source_field_count']) for part in av['display_segments']]
            assert len(bv['lines']) <= 3 and all((width <= 872.001 for width in bv['widths']))
            maxima['rows'] = max(maxima['rows'], len(bv['lines']))
            maxima['width'] = max(maxima['width'], *bv['widths'])
            for stress in (False, True):
                message = ''
                for value in bv['field_values']:
                    value = expanded(value, stress)
                    maxima['field_bytes'] = max(maxima['field_bytes'], len(value.encode()))
                    message = message + '#n' + value if message else value
                maxima['message_bytes'] = max(maxima['message_bytes'], len(message.encode()))
            if bv['lines'] != av['lines']:
                risks = semantic.risks(bv['lines'])
                assert not risks, (selector, risks)
                lengths = [len(visible(line).strip('「」『』（）“”‘’ \t\u3000')) for line in bv['lines']]
                if min(lengths) < 6 or max(lengths) > min(lengths) * 3.5:
                    assert selector == 'STORY_01/SCRIPT/1204.DAT:225:1'
                    shorts.append({'selector': selector, 'lines': bv['lines'], 'lengths': lengths, 'reason': '连续四次动态呼名，保留成对呼唤及完整停顿；五字姓名压力宽度要求分行，默认一字名的短行源于动态姓名。'})
                position = 0
                old_positions = set()
                for line in av['lines'][:-1]:
                    position += len(line)
                    old_positions.add(position)
                position = 0
                for left, right in zip(bv['lines'], bv['lines'][1:]):
                    position += len(left)
                    assert not visible(right).startswith(tuple(semantic.old_layout.FORBID_START))
                    assert not (left.endswith('#Name[1]') and right.startswith('#Name[2]'))
                    if position not in old_positions and visible(left).rstrip('」』）”’').endswith(('…', '—', '―')):
                        new_pauses.append({'selector': selector, 'left': left, 'right': right})
                changes.append({'selector': selector, 'exact_flattened_text': av['text'], 'before': av['lines'], 'after': bv['lines'], 'widths': bv['widths']})
            counts['variants'] += 1
        pages.append(b)
        counts['groups'] += 1
    assert len(decisions) == len(OVERRIDES)
    frozen = (BASE / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    prior = (WRAP / 'planned_pages.jsonl').open(encoding='utf-8')
    for source, old_page, page in zip(frozen, prior, pages, strict=True):
        source, old_page = (json.loads(source), json.loads(old_page))
        for sv, ov, nv in zip(source['variants'], old_page['variants'], page['variants'], strict=True):
            for field, old_value, new_value in zip(sv['source_fields'], ov['field_values'], nv['field_values'], strict=True):
                if old_value != new_value:
                    key = str(maps[page['file']][str(field['field'])])
                    previous = targets[page['file']].setdefault(key, new_value)
                    assert previous == new_value
    assert maxima['field_bytes'] <= 319 and maxima['message_bytes'] <= 383
    with (TASK / 'planned_pages.jsonl').open('w', encoding='utf-8') as handle:
        for page in pages:
            handle.write(json.dumps(page, ensure_ascii=False) + '\n')
    save('script_targets.json', dict(targets))
    save('layout_changes.json', changes)
    save('context_decisions.json', decisions)
    save('pending_layout.json', [])
    summary = {'counts': dict(counts), 'changed_variants': len(changes), 'changed_fields': sum(map(len, targets.values())), 'changed_files': len(targets), 'pending': 0, 'maximums': dict(maxima), 'short_name_exception': shorts, 'new_pauses_for_review': new_pauses, 'wording_and_macros_preserved': True, 'display_boundaries_preserved': True, 'runtime_tested': False}
    save('planner_summary.json', summary)
    dump('最终字库复排修订记录.json', changes, REPORT_DIR)
    record(f'最终字库换行复审完成：{len(changes)}个显示分支、{sum(map(len, targets.values()))}个字段，待处理0，最多3行。连续呼名的动态短行例外单独记录。')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
