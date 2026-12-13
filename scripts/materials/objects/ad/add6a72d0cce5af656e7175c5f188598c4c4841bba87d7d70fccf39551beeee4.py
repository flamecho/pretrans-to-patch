"""Context-reviewed semantic anchors; text itself is frozen and immutable."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from collections import Counter
from continue_intake import W, save, sha, progress
from layout_text import measure_factory, MACRO, DEFAULTS, CLOSE, OPEN, PAUSE
ANCHORS = _ptp_config.value('text_mapping_414af33e49')
ANCHORS.update(_ptp_config.value('text_mapping_7dbb2a08e1'))

def main():
    review = json.loads((W / 'wrap_phrase_review.json').read_text('utf8'))
    assert len(review) == 196 and set(ANCHORS) == set(range(len(review)))
    candidates = [json.loads(l) for l in (W / 'wrapped_text_candidate.jsonl').read_text('utf8').splitlines()]
    keyed = {(r['member'], r['row'], r['field']): r for r in candidates}
    font = json.loads((W / 'candidate_font_sources.json').read_text('utf8'))['candidates'][1]['path']
    measure = measure_factory(font)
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
        if max(widths) > 800:
            invalid.append(dict(index=i, lines=lines, widths=widths))
        after = '/n/'.join(lines)
        assert after.replace('/n/', '') == flat
        target = keyed[r['member'], r['row'], r['field']]
        target['target'] = after
        audit.append(dict(member=r['member'], row=r['row'], index=i, before=r['after'], after=after, anchors=ANCHORS[i], widths=widths, reason='Contextual phrase-group review; retain wording, complete names, noun phrases and verb complements; no line balancing.'))
    save(W / 'wrap_manual_review_audit.json', audit)
    save(W / 'wrap_manual_overwidth.json', invalid)
    if invalid:
        print(json.dumps(invalid, ensure_ascii=False, indent=2))
        raise ValueError('Review overwidth anchors before freezing final layout.')
    dest = W / 'wrapped_text_final.jsonl'
    assert not dest.exists(), 'Inspect prior final wording/layout before retry.'
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in candidates)), 'utf8')
    save(W / 'wrap_review_decisions.json', dict(phrase_pages_reviewed=196, pause_pages_reviewed=91, pause_decision='Reviewed pause semantic groups individually; retained candidate paired ellipsis/dash boundaries. No paired marks split. Uneven sentence/clause lengths intentionally retained.', output_sha256=sha(dest.read_bytes()), flat_text_identical=True, width_stress_limit=800, max_rows=max((r['target'].count('/n/') + 1 for r in candidates)), runtime_tested=False))
    progress('196页短语断点及91页省略号/破折号断点复核完成，逐项保留完整姓名、名词短语和补语；不按长短平衡。最终软换行文本已冻结，控制变量和去软换行后的正文保持一致。')
    print('Final layout', len(candidates), sha(dest.read_bytes()))
if __name__ == '__main__':
    main()
