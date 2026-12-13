"""Only reopen rows that fail the actual native 9/9/10 keyboard limits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from continue_intake import W, save, sha, progress
from layout_text import measure_factory, split_plan, CLOSE, STRESS

def main():
    rows = [json.loads(l) for l in (W / 'wrapped_text_final.jsonl').read_text('utf8').splitlines()]
    measure = measure_factory(W / 'final_font_data/Regular.ttf')
    review = []
    for r in rows:
        if r['kind'] != 'body_or_title_or_prompt':
            continue
        lines = r['target'].split('/n/')
        if max((measure(t, 32, True) for t in lines)) <= 800:
            continue
        before = r['target']
        lines, kinds = split_plan(before, measure)
        r['target'] = '/n/'.join(lines)
        assert before.replace('/n/', '') == r['target'].replace('/n/', '')
        review.append(dict(index=len(review), member=r['member'], row=r['row'], field=r['field'], before=before, after=r['target'], boundary_types=kinds, widths=[measure(t, 32, True) for t in lines]))
    dest = W / 'wrapped_text_native_names_candidate.jsonl'
    assert not dest.exists()
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), 'utf8')
    save(W / 'name_pressure_wrap_review.json', review)
    save(W / 'name_pressure_candidate_summary.json', dict(reopened_rows=len(review), input_sha256=sha((W / 'wrapped_text_final.jsonl').read_bytes()), output_sha256=sha(dest.read_bytes()), stress_names={k: len(v) for k, v in STRESS.items()}, flat_text_identical=True, runtime_tested=False))
    progress(f'按本作实际原生输入调用9/9/10字符复查后，仅{len(review)}个物理页需要增改软换行；字体与冻结正文不变，正在逐项复核新断点。')
    for r in review:
        print(r['index'], r['member'].split('/')[-1] + ':' + str(r['row']), r['boundary_types'], r['after'])
if __name__ == '__main__':
    main()
