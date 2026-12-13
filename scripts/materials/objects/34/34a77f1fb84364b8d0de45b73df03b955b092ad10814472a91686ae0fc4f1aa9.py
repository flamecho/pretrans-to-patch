"""Final visual review: preserve frozen text, fix sparse rows and noun groups."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import copy, json, re
from continue_intake import W, save, sha, progress
from layout_text import shared_measure, CLOSE
ANCHORS = _ptp_config.value('anchors_0fb034f225')

def split(flat, anchors):
    cuts = []
    pos = 0
    for anchor in anchors:
        i = flat.find(anchor, pos)
        assert i >= 0, (anchor, flat)
        cut = i + len(anchor)
        assert cut < len(flat)
        cuts.append(cut)
        pos = cut
    return [flat[a:b] for a, b in zip([0] + cuts, cuts + [len(flat)])]

def main():
    source = W / 'wrapped_text_final.jsonl'
    rows = [json.loads(l) for l in source.read_text('utf8').splitlines()]
    keyed = {(r['member'], r['row'], r['field']): r for r in rows}
    review = json.loads((W / 'wrap_manual_review_audit.json').read_text('utf8'))
    measure = shared_measure()
    changes = []
    invalid = []

    def apply(r, anchors, kind, index):
        key = (r['member'], r['row'], r['field'])
        target = keyed[key]
        before = target['target']
        flat = before.replace('/n/', '')
        lines = split(flat, anchors)
        values = [measure(t, 32, True) for t in lines]
        after = '/n/'.join(lines)
        assert after.replace('/n/', '') == flat
        if max(values) > 800 or len(lines) > 4 or any((t and t[0] in CLOSE for t in lines[1:])):
            invalid.append(dict(index=index, lines=lines, widths=values))
        target['target'] = after
        changes.append(dict(member=r['member'], row=r['row'], field=r['field'], before=before, after=after, anchors=anchors, widths=values, index=index, reason=kind))
        return (after, values)
    for r in review:
        if r['index'] not in ANCHORS:
            continue
        r['after'], r['widths'] = apply(r, ANCHORS[r['index']], 'Visual review: keep complete noun groups and combine unnecessary sparse rows; preserve punctuation where feasible.', r['index'])
        r['anchors'] = ANCHORS[r['index']]
    extra = dict(member='Data/StreamingAssets/snr/0000001_00101.csv', row=194, field=13)
    apply(extra, ['穿着华丽得让人想问'], 'Relative clause contains a quotation question; it is not a sentence-end break.', 239)
    save(W / 'wrap_visual_polish_invalid.json', invalid)
    if invalid:
        print(json.dumps(invalid, ensure_ascii=False, indent=2))
        raise ValueError('Inspect semantic polish width')
    frozen = [json.loads(l) for l in (W / 'reviewed_text_frozen.jsonl').read_text('utf8').splitlines()]
    for a, b in zip(frozen, rows):
        assert a['target'].replace('/n/', '') == b['target'].replace('/n/', '')
        if b['kind'] != 'body_or_title_or_prompt':
            assert a == b
            continue
        ls = b['target'].split('/n/')
        assert len(ls) <= 4
        assert max((measure(t, 32, True) for t in ls)) <= 800
        assert not any((t and t[0] in CLOSE for t in ls[1:]))
        assert not re.search('/(?:first|last)_name/[·・ ]*/n/[·・ ]*/(?:first|last)_name/', b['target'])
    dest = W / 'wrapped_text_release.jsonl'
    assert not dest.exists()
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), 'utf8')
    save(W / 'wrap_visual_polish_audit.json', dict(source_sha256=sha(source.read_bytes()), output_sha256=sha(dest.read_bytes()), changes=changes, runtime_tested=False))
    save(W / 'wrap_manual_review_audit_r2.json', review)
    old = json.loads((W / 'wrap_review_decisions.json').read_text('utf8'))
    save(W / 'wrap_review_decisions_r1.json', old)
    old.update(prior_layout_sha256=old['output_sha256'], output_sha256=sha(dest.read_bytes()), output_path=str(dest), visual_polish_pages=len(changes), additional_quote_relative_clause_context_review=1)
    save(W / 'wrap_review_decisions.json', old)
    progress(f'封包预览后额外复核{len(changes)}页：合并可合并短行，修正姓名/敬称/的字修饰关系与引语问号误断点；只改软换行，全冻结正文及双字体最长姓名宽度再次通过。')
    print('Polished', len(changes), 'pages', sha(dest.read_bytes()))
if __name__ == '__main__':
    main()
