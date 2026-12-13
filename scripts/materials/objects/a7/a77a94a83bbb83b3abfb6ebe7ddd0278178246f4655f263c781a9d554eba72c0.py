"""This title's reviewed phrase cuts; never reuse these textual anchors elsewhere."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from collections import Counter
from continue_intake import W, save, sha, progress
from layout_text import measure_factory, MACRO, DEFAULTS, CLOSE, OPEN, PAUSE
ANCHORS = _ptp_config.value('anchors_71ec9c36c3')
ANCHORS.update(_ptp_config.value('text_mapping_064f46c980'))

def main():
    review = json.loads((W / 'wrap_phrase_review.json').read_text('utf8'))
    assert len(review) == 204 and set(ANCHORS) == set(range(len(review)))
    candidates = [json.loads(l) for l in (W / 'wrapped_text_candidate.jsonl').read_text('utf8').splitlines()]
    keyed = {(r['member'], r['row'], r['field']): r for r in candidates}
    measure = measure_factory(W / 'final_font_data/Regular.ttf')
    audit = []
    invalid = []
    for i, r in enumerate(review):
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
        bad = max(widths) > 800 or any((l[0] in CLOSE for l in lines[1:] if l)) or len(lines) > 4
        if bad:
            invalid.append(dict(index=i, lines=lines, widths=widths))
        after = '/n/'.join(lines)
        assert after.replace('/n/', '') == flat
        keyed[r['member'], r['row'], r['field']]['target'] = after
        audit.append(dict(member=r['member'], row=r['row'], index=i, before=r['after'], after=after, anchors=ANCHORS[i], widths=widths, reason='Individually reviewed semantic groups, names, modifiers and complements. No line balancing.'))
    save(W / 'wrap_manual_review_audit.json', audit)
    save(W / 'wrap_manual_overwidth.json', invalid)
    if invalid:
        print(json.dumps(invalid, ensure_ascii=False, indent=2))
        raise ValueError('Review invalid anchors before final freeze.')
    for r in candidates:
        if r['kind'] != 'body_or_title_or_prompt':
            continue
        lines = r['target'].split('/n/')
        assert all((measure(t, 32, True) <= 800 for t in lines))
        assert not any((t and t[0] in CLOSE for t in lines[1:])), r
    dest = W / 'wrapped_text_final.jsonl'
    assert not dest.exists()
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in candidates)), 'utf8')
    save(W / 'wrap_review_decisions.json', dict(phrase_pages_reviewed=204, pause_pages_reviewed=101, pause_decision='All paired ellipsis/dash breaks individually reviewed, preserve candidate semantic pauses; no split runs.', output_sha256=sha(dest.read_bytes()), flat_text_identical=True, width_stress_limit=800, measurement='max actual final hmtx and FreeType default rounded advances', max_rows=max((r['target'].count('/n/') + 1 for r in candidates)), runtime_tested=False))
    progress('204页短语断点与101页省略号/破折号逐项复核完成，最终软换行已冻结；全部按实际最终字体双度量核验，未改正文或移动姓名宏，保留不等长的语义组。')
    print('Final layout frozen', len(candidates), sha(dest.read_bytes()))
if __name__ == '__main__':
    main()
