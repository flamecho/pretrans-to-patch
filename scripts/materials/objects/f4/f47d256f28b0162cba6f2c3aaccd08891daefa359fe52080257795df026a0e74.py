"""Title-local semantic review under the native 9/9/10 input bound."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from continue_intake import W, save, sha, progress
from layout_text import measure_factory, CLOSE, STRESS
ANCHORS = _ptp_config.value('anchors_b1f006db07')
ANCHORS.update(_ptp_config.value('text_mapping_ba0518ac49'))

def main():
    source = W / 'wrapped_text_native_names_candidate.jsonl'
    rows = [json.loads(l) for l in source.read_text('utf8').splitlines()]
    keyed = {(r['member'], r['row'], r['field']): r for r in rows}
    review = json.loads((W / 'name_pressure_wrap_review.json').read_text('utf8'))
    assert set(ANCHORS) == {r['index'] for r in review if 3 in r['boundary_types']}
    measure = measure_factory(W / 'final_font_data/Regular.ttf')
    decisions = []
    invalid = []
    for r in review:
        i = r['index']
        if i not in ANCHORS:
            continue
        flat = r['after'].replace('/n/', '')
        cuts = []
        pos = 0
        for anchor in ANCHORS[i]:
            a = flat.find(anchor, pos)
            assert a >= 0, (i, anchor, flat)
            cut = a + len(anchor)
            assert cut < len(flat), (i, 'terminal anchor')
            cuts.append(cut)
            pos = cut
        lines = [flat[a:b] for a, b in zip([0] + cuts, cuts + [len(flat)])]
        widths = [measure(t, 32, True) for t in lines]
        if max(widths) > 800 or len(lines) > 4 or any((t and t[0] in CLOSE for t in lines[1:])):
            invalid.append(dict(index=i, lines=lines, widths=widths))
        target = keyed[r['member'], r['row'], r['field']]
        target['target'] = '/n/'.join(lines)
        decisions.append(dict(r, after=target['target'], widths=widths, anchors=ANCHORS[i], review='Names, noun phrases and complements retained; no balance objective.'))
    save(W / 'name_pressure_manual_invalid.json', invalid)
    save(W / 'name_pressure_manual_decisions.json', decisions)
    if invalid:
        for r in invalid:
            print(r)
        raise ValueError('Inspect invalid semantic cuts.')
    for r in rows:
        if r['kind'] != 'body_or_title_or_prompt':
            continue
        assert max((measure(t, 32, True) for t in r['target'].split('/n/'))) <= 800
        assert not any((t and t[0] in CLOSE for t in r['target'].split('/n/')[1:]))
        assert '/last_name//n//first_name/' not in r['target'], r
    dest = W / 'wrapped_text_release.jsonl'
    assert not dest.exists()
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), 'utf8')
    save(W / 'final_layout_freeze.json', dict(path=str(dest), sha256=sha(dest.read_bytes()), initial_semantic_review='wrap_review_decisions.json', native_limit_reopened=len(review), new_phrase_context_reviews=len(decisions), new_pause_reviews=sum((2 in r['boundary_types'] for r in review)), max_rows=max((r['target'].count('/n/') + 1 for r in rows)), stress_names={k: len(v) for k, v in STRESS.items()}, runtime_tested=False))
    progress('姓名9/9/10压力复核完成：380个重开物理页、126处新增短语断点逐条审核，15处停顿语义复核；最终全部正文零超宽，姓与名相邻宏不拆行，正文冻结不变。')
    print('Release text frozen', sha(dest.read_bytes()))
if __name__ == '__main__':
    main()
