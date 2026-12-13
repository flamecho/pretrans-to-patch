"""Apply this title's reviewed cut moves while preserving other approved cuts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import struct
from intake import ROOT, REPORT, progress, save
from build_text_revision import MACRO, repack_scene
from audit_current_text import appended_pool_scb
from _lib import bezel_voltage as B

def cut_positions(wrapped):
    positions = []
    offset = 0
    for line in wrapped.split('\n')[:-1]:
        offset += len(line)
        positions.append(offset)
    return positions

def main():
    stage = ROOT / 'text_revision_v1'
    fallback = json.loads((stage / 'wrap_fallback_review.json').read_text(encoding='utf-8'))
    ledger = json.loads((stage / 'soft_wrap_ledger.json').read_text(encoding='utf-8'))
    metrics = json.loads((ROOT / 'font_full_v3/metrics.json').read_text(encoding='utf-8'))
    plan = json.loads((ROOT / 'wrap_review_plan.json').read_text(encoding='utf-8'))
    reviewed = {i for first, last in plan['reviewed_ranges'] for i in range(first, last + 1)}
    assert reviewed == set(range(len(fallback)))
    by_key = {(row['script'], row['pool_index']): row for row in ledger}
    assert len(by_key) == len(ledger)

    def measure(text):
        text = MACRO.sub('刘慕容司徒', text)
        pen = right = 0
        for char in text:
            metric = metrics[char]
            if metric['bbox']:
                right = max(right, pen + metric['left'] + metric['bbox'][2])
            pen += metric['advance']
        return max(right, pen)
    cuts = {}
    changed = {}
    for edit in plan['overrides']:
        row = fallback[edit['fallback_index']]
        key = (row['script'], row['pool_index'])
        original = by_key[key]
        assert row['text'] == original['frozen']
        positions = cuts.setdefault(key, set(cut_positions(original['wrapped'])))
        assert row['cut'] in positions
        assert row['text'].count(edit['cut_before']) == 1
        target = row['text'].index(edit['cut_before'])
        assert 0 < target < len(row['text'])
        positions.remove(row['cut'])
        positions.add(target)
    for key, positions in cuts.items():
        frozen = by_key[key]['frozen']
        points = [0, *sorted(positions), len(frozen)]
        changed[key] = '\n'.join((frozen[a:b] for a, b in zip(points, points[1:])))
    invalid = []
    for key, wrapped in changed.items():
        assert wrapped.replace('\n', '') == by_key[key]['frozen']
        for line in wrapped.split('\n'):
            if not line or measure(line) > 1270:
                invalid.append({'script': key[0], 'pool_index': key[1], 'wrapped': wrapped, 'line': line, 'width': measure(line)})
    if invalid:
        save(ROOT / 'wrap_review_width_candidates.json', invalid)
        print(json.dumps({'status': 'REVIEW_NEEDED', 'invalid': invalid}, ensure_ascii=False, indent=2))
        return
    data = (stage / 'script.nxonnx32.bea').read_bytes()
    by_script = {}
    for (script, index), text in changed.items():
        by_script.setdefault(script, {})[index] = text
    changed_members = {}
    for member in B.members(data):
        script = Path(member[0]).stem
        if not member[0].startswith('script/ja/') or script not in by_script:
            continue
        raw = B.unpack(data, member)
        (before, code, labels), _ = appended_pool_scb(raw)
        new = bytearray(raw)
        index, pool = (struct.unpack_from('<I', raw, 24)[0], struct.unpack_from('<I', raw, 32)[0])
        for slot, text in by_script[script].items():
            assert text.replace('\n', '') == before[slot].replace('\n', '')
            struct.pack_into('<I', new, index + 4 + 4 * slot, len(new) - pool)
            new.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<I', new, 36, len(new) - pool)
        (_, new_code, new_labels), _ = appended_pool_scb(bytes(new))
        assert code == new_code and labels == new_labels
        changed_members[member[0]] = bytes(new)
    destination = ROOT / 'text_revision_v2_reviewed'
    assert not destination.exists()
    destination.mkdir()
    (destination / 'script.nxonnx32.bea').write_bytes(repack_scene(data, changed_members))
    for row in ledger:
        key = (row['script'], row['pool_index'])
        if key in changed:
            row['wrapped'] = changed[key]
            row['line_widths_stress'] = [measure(line) for line in row['wrapped'].split('\n')]
            row['boundary_review'] = 'current_model_contextual_review'
        assert row['wrapped'].replace('\n', '') == row['frozen']
        assert all((0 <= width <= 1270 for width in row['line_widths_stress']))
        assert len(row['wrapped'].split('\n')) <= 4
    short = [row for row in ledger if any((len(MACRO.sub('夏美', line).strip('「」『』()（）……！？。')) <= 3 for line in row['wrapped'].split('\n')))]
    save(destination / 'soft_wrap_ledger.json', ledger)
    save(destination / 'short_line_review_candidates.json', short)
    save(REPORT / '语义断点人工复核.json', {'reviewed_fallback_boundaries': len(fallback), 'boundary_move_instructions': len(plan['overrides']), 'overridden_records': len(changed), 'short_line_candidates': len(short), 'flattened_wording_unchanged': True, 'other_existing_soft_cuts_preserved': True, 'scope': 'soft-LF boundary review only'})
    progress(f'本册{len(fallback)}处句中/停顿断点已复核，{len(changed)}条正文的边界位置已定点调整；其余既有软断点保留，正文去软LF逐字一致，默认与五字姓名宽度均通过。')
    print(json.dumps({'status': 'PASS', 'output': str(destination), 'reviewed_overrides': len(changed), 'short_candidates': len(short)}, ensure_ascii=False, indent=2))
    for index, row in enumerate(short):
        print('SHORT', index, repr(row['wrapped']))
if __name__ == '__main__':
    main()
