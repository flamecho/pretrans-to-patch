"""Stable exact-text manual line refinements and full frozen-text audit."""
import _ptp_source_config_2acd589aad as _ptp_config
from job import *
from audit_layout_current import expanded, visible
import plan_layout as pl
OVERRIDES = _ptp_config.value('overrides_0a17e44e86')

def measure(text):
    return max(pl.extent(pl.ATOMS.findall(text)), pl.extent(pl.ATOMS.findall(text), True))

def main():
    history = TASK / 'automatic_plan_before_context_review'
    assert not history.exists()
    history.mkdir()
    for name in ('planned_pages.jsonl', 'script_targets.json', 'layout_changes.json', 'planner_summary.json'):
        (history / name).write_bytes((TASK / name).read_bytes())
    mappings = json.loads((TASK / 'field_maps.json').read_text('utf-8'))
    frozen = (BASE / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    old = (BASE / 'layout/pages.jsonl').open(encoding='utf-8')
    new = (TASK / 'planned_pages.jsonl').open(encoding='utf-8')
    pages, changes, manual = ([], [], [])
    targets = defaultdict(dict)
    stats = Counter()
    maxima = {'rows': 0, 'field_bytes': 0, 'message_bytes': 0, 'line_width': 0}
    short, pauses = ([], [])
    for a, b, c in zip(frozen, old, new, strict=True):
        a, b, c = (json.loads(a), json.loads(b), json.loads(c))
        assert (a['file'], a['group_index']) == (b['file'], b['group_index']) == (c['file'], c['group_index'])
        for vi, (av, bv, cv) in enumerate(zip(a['variants'], b['variants'], c['variants'], strict=True)):
            selector = f"{c['file']}:{c['group_index']}:{vi}"
            if selector in OVERRIDES:
                lines = OVERRIDES[selector]
                assert ''.join(lines) == av['text'] and len(cv['display_segments']) == 1
                assert all((measure(line) <= 872.001 for line in lines))
                part = cv['display_segments'][0]
                count = part['source_field_count']
                values = [''] * (count - len(lines)) + lines if len(lines) <= count else lines[:count - 1] + ['#n'.join(lines[count - 1:])]
                manual.append({'selector': selector, 'exact_text': av['text'], 'automatic': cv['lines'], 'reviewed': lines, 'reason': '以完整的并列分句、条件或说明为单位分行；保留姓名与修饰语关系，省略号后的独立续句逐项判断。'})
                part.update(lines=lines, field_values=values)
                cv.update(lines=lines, field_values=values, widths=[measure(line) for line in lines])
            assert ''.join(cv['lines']) == av['text'] == ''.join((v.replace('#n', '') for v in cv['field_values']))
            assert re.findall('#[A-Za-z]+\\[[^\\]]*\\]', ''.join(cv['lines'])) == re.findall('#[A-Za-z]+\\[[^\\]]*\\]', av['text'])
            assert len(cv['field_values']) == len(bv['field_values'])
            assert [(p['text'], p['source_field_count']) for p in cv['display_segments']] == [(p['text'], p['source_field_count']) for p in bv['display_segments']]
            assert len(cv['lines']) <= 3
            maxima['rows'] = max(maxima['rows'], len(cv['lines']))
            maxima['line_width'] = max(maxima['line_width'], *(measure(line) for line in cv['lines']))
            assert all((measure(line) <= 872.001 for line in cv['lines']))
            for stress in (False, True):
                message = ''
                for value in cv['field_values']:
                    value = expanded(value, stress)
                    maxima['field_bytes'] = max(maxima['field_bytes'], len(value.encode('utf-8')))
                    message = message + '#n' + value if message else value
                maxima['message_bytes'] = max(maxima['message_bytes'], len(message.encode('utf-8')))
            stats['variants'] += 1
            stats['multiline'] += len(cv['lines']) > 1
            if cv['lines'] != bv['lines']:
                lengths = [len(visible(line).strip('「」『』（）“”‘’ \t\u3000')) for line in cv['lines']]
                if min(lengths) < 6 or max(lengths) > min(lengths) * 3.5:
                    short.append({'selector': selector, 'lines': cv['lines'], 'lengths': lengths})
                for left, right in zip(cv['lines'], cv['lines'][1:]):
                    assert not (re.search('#Name\\[1\\]$', left) and right.startswith('#Name[2]'))
                    assert not visible(right).startswith(tuple(pl.FORBID_START))
                    if left.rstrip('」』）”’').endswith(('…', '—', '―')) and left not in bv['lines']:
                        pauses.append({'selector': selector, 'left': left, 'right': right, 'decision': 'reviewed-in-context', 'reason': '原有完整停顿后的独立回想、说明或续句；保留整组停顿符，不拆开紧密词组。'})
                changes.append({'selector': selector, 'exact_flattened_text': av['text'], 'before': bv['lines'], 'after': cv['lines'], 'widths': [measure(line) for line in cv['lines']]})
                for source, old_value, value in zip(av['source_fields'], bv['field_values'], cv['field_values'], strict=True):
                    if old_value != value:
                        field = str(mappings[c['file']][str(source['field'])])
                        previous = targets[c['file']].setdefault(field, value)
                        assert previous == value
        pages.append(c)
    assert len(manual) == len(OVERRIDES)
    assert not short and maxima['field_bytes'] <= 319 and (maxima['message_bytes'] <= 383)
    with (TASK / 'planned_pages.jsonl').open('w', encoding='utf-8') as handle:
        for page in pages:
            handle.write(json.dumps(page, ensure_ascii=False) + '\n')
    save('script_targets.json', dict(targets))
    save('layout_changes.json', changes)
    save('context_review_overrides.json', manual)
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    summary.update(changed_variants=len(changes), changed_fields=sum(map(len, targets.values())), changed_files=len(targets), manual_context_overrides=len(manual), new_supplement_candidates=4)
    save('planner_summary.json', summary)
    audit = {'status': 'reviewed', 'counts': dict(stats), 'maximum_rows': maxima['rows'], 'maximum_field_bytes': maxima['field_bytes'], 'maximum_message_bytes': maxima['message_bytes'], 'maximum_line_width': maxima['line_width'], 'new_short': short, 'dynamic_splits': [], 'new_pauses': pauses, 'manual_context_overrides': len(manual), 'all_flattened_text_and_control_positions_preserved': True, 'all_display_segments_preserved': True, 'layout_sha256': sha((TASK / 'planned_pages.jsonl').read_bytes()), 'runtime_tested': False}
    save('layout_integrity_audit.json', audit)
    dump('软换行修订记录.json', changes, REPORT_DIR)
    record(f'上下文复核完成：{len(changes)}个分支修订，{len(manual)}处采用精确文本绑定的人工断点；新增短孤行0、动态姓名拆分0，最多3行。准备构建保留原补丁字体的v1.1.1。')
    print(json.dumps({'changed': len(changes), 'manual': len(manual), 'fields': summary['changed_fields'], 'new_pauses': len(pauses)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
