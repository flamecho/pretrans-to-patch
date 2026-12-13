"""Apply reviewed exact wording breakpoints and propagate identical sentences."""
from project import *
from plan_script_layout import Wrapper

def main():
    wrapper = Wrapper()
    records = {r['id']: r for r in json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))}
    plans = json.loads((WORK / 'script_layout_plan.json').read_text('utf8'))
    planmap = {p['record']: p for p in plans}
    overrides = json.loads((WORK / 'wrap_overrides.json').read_text('utf8'))
    bytext = {}
    pending = []
    for row in (WORK / 'body_semantic_overrides.tsv').read_text('utf8').splitlines():
        if not row:
            continue
        rid, value = row.split('\t')
        lines = value.split('|')
        p = planmap[rid]
        if ''.join(lines) != records[rid]['target']:
            pending.append({'record': rid, 'issue': 'frozen_wording_mismatch', 'expected': records[rid]['target'], 'given': ''.join(lines)})
            continue
        widths = [wrapper.width(line, p['size']) for line in lines]
        if len(lines) > p['maxrows'] or max(widths) > p['width'] + 0.001:
            pending.append({'record': rid, 'issue': 'width_or_rows', 'widths': widths, 'lines': lines})
            continue
        bytext[''.join(lines)] = lines
        overrides[rid] = lines
    for rid, p in planmap.items():
        lines = bytext.get(records[rid]['target'])
        if lines and len(lines) <= p['maxrows'] and (max((wrapper.width(line, p['size']) for line in lines)) <= p['width'] + 0.001):
            overrides[rid] = lines
    changes = []
    for rid, lines in overrides.items():
        p = planmap[rid]
        assert ''.join(lines) == records[rid]['target'], rid
        assert len(lines) <= p['maxrows'] and max((wrapper.width(line, p['size']) for line in lines)) <= p['width'] + 0.001, rid
        if lines != p['lines']:
            changes.append({'record': rid, 'before': p['lines'], 'after': lines})
        p['lines'] = lines
        p['measured_widths'] = [wrapper.width(line, p['size']) for line in lines]
        p['fallback'] = []
        p['manual_review'] = True
    save(WORK / 'wrap_overrides.json', overrides)
    save(WORK / 'body_semantic_overrides_pending.json', pending)
    save(WORK / 'script_layout_plan.json', plans)
    save(WORK / 'script_layout_phrase_review.json', [{'record': p['record'], 'kind': p['kind'], 'text': records[p['record']]['target'], **f} for p in plans for f in p['fallback']])
    save(WORK / 'body_semantic_override_changes.json', changes)
    log(f'人工语义断点表复核并传播相同正文：累计{len(overrides)}记录，新增改变{len(changes)}处，{len(pending)}处仍需修正；已应用项正文逐字不变、姓名宏/字宽/单段行数一致。')
    print(json.dumps(pending, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
