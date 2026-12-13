"""Temptation-only semantic anchors; never a reusable translation or wrap table."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json, re
from collections import Counter
from continue_intake import W, save, sha, progress
from layout_text import shared_measure, CLOSE, OPEN, MACRO
ANCHORS = _ptp_config.value('anchors_d83a211e0f')
ANCHORS.update(_ptp_config.value('text_mapping_92f2f999f9'))

def main():
    review = json.loads((W / 'wrap_phrase_review.json').read_text('utf8'))
    assert len(review) == 239 and set(ANCHORS) == set(range(len(review)))
    rows = [json.loads(l) for l in (W / 'wrapped_text_candidate.jsonl').read_text('utf8').splitlines()]
    keyed = {(r['member'], r['row'], r['field']): r for r in rows}
    measure = shared_measure()
    audit = []
    invalid = []
    for i, r in enumerate(review):
        flat = r['after'].replace('/n/', '')
        cuts = []
        pos = 0
        for anchor in ANCHORS[i]:
            p = flat.find(anchor, pos)
            assert p >= 0, (i, anchor, flat)
            cut = p + len(anchor)
            assert cut < len(flat), (i, anchor, 'terminal anchor')
            cuts.append(cut)
            pos = cut
        lines = [flat[a:b] for a, b in zip([0] + cuts, cuts + [len(flat)])]
        values = [measure(t, 32, True) for t in lines]
        after = '/n/'.join(lines)
        bad = max(values) > 800 or len(lines) > 4 or any((l and l[0] in CLOSE for l in lines[1:]))
        if bad:
            invalid.append(dict(index=i, lines=lines, widths=values))
        assert after.replace('/n/', '') == flat
        keyed[r['member'], r['row'], r['field']]['target'] = after
        audit.append(dict(member=r['member'], row=r['row'], field=r['field'], index=i, before=r['after'], after=after, anchors=ANCHORS[i], widths=values, selected_visual_sample=i in [1, 88, 167, 223], review='Individually reviewed semantic groups, modifiers, names, honorifics and complements. No line balancing.'))
    save(W / 'wrap_manual_review_audit.json', audit)
    save(W / 'wrap_manual_overwidth.json', invalid)
    if invalid:
        print(json.dumps(invalid, ensure_ascii=False, indent=2))
        raise ValueError('Review invalid semantic anchors before freezing.')
    freezes = [json.loads(l) for l in (W / 'reviewed_text_frozen.jsonl').read_text('utf8').splitlines()]
    for old, r in zip(freezes, rows):
        assert old['target'].replace('/n/', '') == r['target'].replace('/n/', '')
        if r['kind'] != 'body_or_title_or_prompt':
            assert old == r
            continue
        assert max((measure(t, 32, True) for t in r['target'].split('/n/'))) <= 800
        assert not any((t and t[0] in CLOSE for t in r['target'].split('/n/')[1:]))
        assert not re.search('/(?:first|last)_name/[·・ ]*/n/[·・ ]*/(?:first|last)_name/', r['target'])
    dest = W / 'wrapped_text_final.jsonl'
    assert not dest.exists()
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), 'utf8')
    save(W / 'wrap_review_decisions.json', dict(phrase_pages_reviewed=239, pause_pages_reviewed=140, pause_decision='All paired ellipsis/dash contexts individually reviewed; candidate semantic pauses retained. None splits a pause run.', output_sha256=sha(dest.read_bytes()), flat_text_identical=True, width_stress_limit=800, measurement='maximum over final Serif600/Sans400 hmtx and FreeType default rounded advances', max_rows=max((r['target'].count('/n/') + 1 for r in rows)), stress_names={'surname': 9, 'given_name': 9, 'pet': 10}, runtime_tested=False))
    progress('239页短语断点及140页停顿断点完成语义复核；最终显式换行按宋黑两种字体与9/9/10最长姓名校验，保留姓名相邻宏及冻结正文。')
    print('Final text frozen', sha(dest.read_bytes()))
if __name__ == '__main__':
    main()
