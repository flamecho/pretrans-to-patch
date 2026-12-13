"""Merge reviewed line cuts and separately documented wording corrections."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, sha
from text_contract import SOFT, read_rows, macro_counts
from reflow_story import TAG

def key(row):
    return (row['pid'], row['sheet'], row['row'])

def main():
    evidence = json.loads((ROOT / 'semantic_review/evidence.json').read_text('utf8'))
    assert evidence['status'] == 'PASS_semantic_review_static'
    for relative, digest in evidence['source_hashes'].items():
        assert sha((ROOT / relative).read_bytes()) == digest, ('semantic input drift', relative)
    rows = read_rows(ROOT / 'story_reflowed.jsonl')
    metrics = {key(r): r for r in read_rows(ROOT / 'semantic_review/all_line_metrics.jsonl')}
    assert len(metrics) == len(rows)
    overrides = {key(r): r for r in read_rows(ROOT / 'semantic_review/overrides.jsonl')}
    wording_path = ROOT / 'semantic_review/wording_overrides.jsonl'
    wording = {key(r): r for r in read_rows(wording_path)} if wording_path.exists() else {}
    changes = []
    wording_changes = []
    for row in rows:
        selector = key(row)
        if selector in overrides:
            change = overrides[selector]
            assert row['target'] == change['before'], selector
            assert SOFT.sub('', change['before']) == SOFT.sub('', change['after']), selector
            assert len(SOFT.split(change['before'])) == len(SOFT.split(change['after'])), selector
            row['target'] = change['after']
            row['layout']['manual_semantic_revision'] = change['reason']
            changes.append(selector)
        if selector in wording:
            change = wording[selector]
            before = change.get('before', change.get('original_before'))
            after = change.get('after', change.get('target'))
            assert isinstance(before, str) and isinstance(after, str), change
            assert SOFT.sub('', row['target']) == SOFT.sub('', before), selector
            assert macro_counts(row['target']) == macro_counts(after), selector
            assert TAG.findall(row['target']) == TAG.findall(after), selector
            assert len(SOFT.split(row['source'])) == len(SOFT.split(after)), selector
            row['target'] = after
            row['target_flat_rich'] = SOFT.sub('', after)
            row['layout']['manual_wording_revision'] = change['reason']
            row['provenance']['final_wording_review'] = change
            wording_changes.append(selector)
        assert macro_counts(row['source']) == macro_counts(row['target']), selector
        assert len(SOFT.split(row['source'])) == len(SOFT.split(row['target'])), selector
        assert SOFT.sub('', row['target']) == row['target_flat_rich'], selector
        metric = metrics[selector]
        assert metric['window'] == row['layout']['window'], selector
        assert metric['source_lines'] == row['layout']['source_lines'], selector
        assert metric['width_limit'] == row['layout']['width'], selector
        row['layout']['line_widths'] = metric['line_widths']
        if metric['source_lines'] > 1:
            assert max(metric['line_widths']) <= metric['width_limit'] + 0.001, selector
        row['status'] = 'final_reviewed_layout_static'
    assert set(changes) == set(overrides)
    assert set(wording_changes) == set(wording)
    assert len(rows) == 35268
    path = ROOT / 'story_final.jsonl'
    path.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf8')
    report = dict(status='PASS_final_story_invariants', entries=len(rows), manual_wrap_revisions=len(changes), final_wording_revisions=len(wording_changes), sha256=sha(path.read_bytes()), runtime_tested=False, semantic_evidence=evidence, inputs={name: sha((ROOT / name).read_bytes()) for name in ('story_reflowed.jsonl', 'semantic_review/overrides.jsonl', 'semantic_review/evidence.json', 'semantic_review/all_line_metrics.jsonl', 'story_intake/story_ledger.jsonl')})
    if wording_path.exists():
        report['inputs']['semantic_review/wording_overrides.jsonl'] = sha(wording_path.read_bytes())
    (ROOT / 'story_final_status.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Final story', len(rows), 'wrap changes', len(changes), 'wording', len(wording_changes), flush=True)
if __name__ == '__main__':
    main()
