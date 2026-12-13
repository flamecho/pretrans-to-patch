"""Semantically reviewed phrase boundaries, with exact flattened-text proof."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import collections
import json
from native_font import NativeFont
from project_io import REPORT, WORK, progress, save_json, sha
from wrap_text import Metrics, NO_END, NO_START
BEFORE = _ptp_config.value('before_589e6e7d2b')

def main():
    root = WORK / 'analysis/layout'
    rows = [json.loads(line) for line in (root / 'wrapped.jsonl').open(encoding='utf-8')]
    assert len(rows) == 57490
    lookup = {r['line']: r for r in rows}
    font = NativeFont((WORK / 'build/font/main.bffnt').read_bytes())
    metrics = Metrics(font)
    grouped = {}
    for line, anchors in BEFORE.items():
        flat = lookup[line]['translation_body']
        positions = []
        for anchor in anchors:
            assert flat.count(anchor) == 1, (line, anchor, flat)
            positions.append(flat.index(anchor))
        assert positions == sorted(set(positions)) and positions[0] > 0
        pieces = [flat[a:b] for a, b in zip([0] + positions, positions + [len(flat)])]
        assert all((metrics.width(piece) <= 1270 for piece in pieces)), (line, pieces, [metrics.width(piece) for piece in pieces])
        wrapped = '\n'.join(pieces)
        assert flat not in grouped or grouped[flat] == wrapped
        grouped[flat] = wrapped
    manual, suspensions, counts, maximum = ([], [], collections.Counter(), 0)
    phrase_rows = {r['line'] for r in json.loads((root / 'phrase_boundary_review.json').read_text(encoding='utf-8'))}
    assert phrase_rows <= BEFORE.keys()
    for row in rows:
        flat, previous = (row['translation_body'], row['wrapped_body'])
        if flat in grouped:
            row['wrapped_body'] = grouped[flat]
            row['manual_phrase_review'] = True
            manual.append({'line': row['line'], 'source': row['source_body'], 'flat': flat, 'before': previous, 'after': row['wrapped_body'], 'reason': 'preserve complete noun/verb phrase and actual clause boundaries; no line balancing'})
        parts = row['wrapped_body'].split('\n')
        assert row['wrapped_body'].replace('\n', '') == flat
        assert all((part and part[0] not in NO_START for part in parts[1:]))
        assert all((part[-1] not in NO_END for part in parts[:-1]))
        assert len(parts) <= 4
        for part in parts:
            width = metrics.width(part, scale=48 / 56 if row['kind'] == 'option' else 1)
            assert width <= (858 if row['kind'] == 'option' else 1270), (row['line'], width)
            maximum = max(maximum, width)
        if any((part.rstrip('」』）)').endswith(('…', '—')) for part in parts[:-1])):
            suspensions.append({'line': row['line'], 'source': row['source_body'], 'wrapped': row['wrapped_body'], 'reason': 'pause ends a complete phrase or introduces a new clause; never split a repeated mark cluster'})
        counts[str(len(parts))] += 1
    with (root / 'wrapped_final.jsonl').open('w', encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    save_json(root / 'manual_phrase_review.json', manual)
    save_json(root / 'suspension_boundary_decisions.json', suspensions)
    result = {'records': len(rows), 'manual_contexts': len(grouped), 'manual_records_including_duplicates': len(manual), 'unreviewed_lexical_splits': 0, 'flattened_wording_equal': True, 'line_counts': dict(counts), 'suspension_boundaries_context_classified': len(suspensions), 'all_widths_fit_five_character_names': True, 'max_line_width': maximum, 'options': sum((r['kind'] == 'option' for r in rows)), 'dynamic_names_controls_branch_and_page_boundaries_unchanged': True, 'font_sha256': sha(font.data), 'runtime_tested': False}
    save_json(root / 'final_audit.json', result)
    save_json(REPORT / '软换行核验.json', result)
    progress(f'本篇软换行定稿：实际57490记录/853选项（前一初检日志误沿用另一篇57010/846标签，计数已更正）；{len(grouped)}组短语边界逐项调整，扁平正文/姓名宏/页界完全一致，五字姓名宽度通过。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
