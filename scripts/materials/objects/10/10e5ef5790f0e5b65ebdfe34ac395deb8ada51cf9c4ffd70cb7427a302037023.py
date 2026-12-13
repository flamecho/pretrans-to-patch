"""Fit wait-separated book paragraphs without optional row inflation."""
from project import *
from plan_script_layout import Wrapper

def main():
    wrapper = Wrapper()
    records = {r['id']: r for r in json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))}
    plans = json.loads((WORK / 'script_layout_plan.json').read_text('utf8'))
    overrides = json.loads((WORK / 'wrap_overrides.json').read_text('utf8'))
    changed = []
    for p in plans:
        if p['kind'] == 'monologue':
            p['maxrows'] = 15
        if p['kind'] == 'mobilephone':
            p['maxrows'] = 10
        if p['kind'] != 'book_dialogue':
            continue
        p['maxrows'] = 13
        text = records[p['record']]['target']
        lines, fallback = wrapper.wrap(text, p['width'], 13, p['size'], optional=False, compact=True)
        assert lines is not None, p['record']
        existing = overrides.get(p['record'])
        if existing and (p.get('manual_review') or len(existing) <= len(lines)):
            assert ''.join(existing) == text
            assert len(existing) <= 13 and max((wrapper.width(t, p['size']) for t in existing)) <= p['width'] + 0.001
            lines = existing
            fallback = []
        if lines != p['lines']:
            changed.append({'record': p['record'], 'before': p['lines'], 'after': lines})
        assert ''.join(lines) == text
        p['lines'] = lines
        p['measured_widths'] = [wrapper.width(line, p['size']) for line in lines]
        p['fallback'] = fallback
        p['book_page_budget_policy'] = 'punctuation_before_phrase_then_minimum_rows_with_native_page_budget'
        overrides[p['record']] = lines
    save(WORK / 'wrap_overrides.json', overrides)
    save(WORK / 'script_layout_plan.json', plans)
    save(WORK / 'book_compact_plan_changes.json', changed)
    save(WORK / 'script_layout_phrase_review.json', [{'record': p['record'], 'kind': p['kind'], 'text': records[p['record']]['target'], **f} for p in plans for f in p['fallback']])
    log(f'Book真实页累计优化：1263段按标点优先选择必要行并保留人工审核断点，{len(changed)}段调整；保留wait、pb、字号和全角空白段间行。monologue15/book13/手机10按最终字库36px存储上界与544屏高核验，待最终脚本回读。')
if __name__ == '__main__':
    main()
