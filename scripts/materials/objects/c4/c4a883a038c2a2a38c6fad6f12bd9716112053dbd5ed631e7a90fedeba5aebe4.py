"""Merge reviewed LF-only decisions and audit the final native page geometry."""
from bisect import bisect_right
from collections import Counter
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
from layout_translations import Layout, TAG
ROOT = Path(__file__).resolve().parent
OPEN = set('「『《【（［([{')
CLOSE = set('，。、；：！？,.!?;:）)]」』”’》〉】〕〗…—―─～~')
HANG = set('\u3000、。，．・？！゛゜ヽヾゝゞ々ー～）］｝」』〕〉》】〟’”ぁぃぅぇぉっゃゅょゎァィゥェォヵヶッャュョヮ,.-')

def read(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))

def dump(name, obj):
    (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def with_cuts(flat, cuts):
    assert len(cuts) == len(set(cuts))
    result = flat
    for cut in sorted(cuts, reverse=True):
        assert 0 < cut < len(flat)
        result = result[:cut] + '\n' + result[cut:]
    return result

def measure(layout, row, wrapped):
    flat = wrapped.replace('\n', '')
    assert flat == row['translation_frozen'], (row['id'], 'frozen text changed')
    assert TAG.findall(wrapped) == TAG.findall(flat), (row['id'], 'tag changed')
    assert '\r' not in wrapped and (not wrapped.startswith('\n')) and (not wrapped.endswith('\n'))
    assert '\n\n' not in wrapped
    atoms = layout.atoms(flat)
    cuts = [match.start() - index for index, match in enumerate(re.finditer('\n', wrapped))]
    for atom in atoms:
        assert not any((atom.start < cut < atom.end for cut in cuts)), (row['id'], 'split macro')
    if row['kind'] == 'choice':
        assert not cuts, (row['id'], 'multiline choice')
        width = sum((a.width for a in atoms)) + max(0, len(atoms) - 1)
        assert width <= 960, (row['id'], 'choice width', width)
        return {'widths': [width], 'height': 28, 'line_heights': [28], 'hanging_used': False}
    indent = atoms[0].size if atoms and row['window'] in {'normal', 'kyara', 'heroine', 'monologue'} and (atoms[0].display[0] in OPEN) else 0
    widths = [0] + [indent] * len(cuts)
    heights = [0] * len(widths)
    first = {}
    hanging_used = False
    for atom in atoms:
        line = bisect_right(cuts, atom.start)
        widths[line] += atom.width
        heights[line] = max(heights[line], atom.size)
        first.setdefault(line, atom.display)
        runtime_char = layout.mapping.get(atom.display, atom.display)
        allowance = 58 if len(runtime_char) == 1 and runtime_char in HANG else 0
        assert widths[line] <= 654 + allowance, (row['id'], 'native auto-wrap', widths, atom.display)
        hanging_used |= widths[line] > 654
    assert len(widths) <= 4 and all(heights), (row['id'], 'empty/excess line')
    height = sum(heights) + 11 * (len(heights) - 1)
    assert height <= 125, (row['id'], 'height', heights, height)
    assert all((first[i][0] not in CLOSE for i in range(1, len(widths)))), (row['id'], 'leading punctuation')
    return {'widths': widths, 'height': height, 'line_heights': heights, 'hanging_used': hanging_used}

def main():
    source = ROOT / 'analysis/translations-wrapped.json'
    source_blob = source.read_bytes()
    rows = json.loads(source_blob)
    by_id = {r['id']: r for r in rows}
    assert len(by_id) == len(rows) == 53812
    overrides = {}
    files = ['layout_review_overrides_font.json', 'layout_review_overrides_native.json']
    origins = {}
    for name in files:
        values = read(name)
        for ident, value in values.items():
            assert ident in by_id and ident not in overrides, (name, ident, 'unexpected overlap')
            assert value.replace('\n', '') == by_id[ident]['translation_frozen']
            overrides[ident] = value
            origins[ident] = name
    manual_plans = {'KS:137:message:176': [('before', '该做决断')], 'KS:154:message:104': [('after', '仆人，'), ('after', '现实中才会诞生')], 'KS:140:message:133': [('before', '○□△▽」')], 'KS:186:message:154': [('before', '□◆◇~」')]}
    for ident, plan in manual_plans.items():
        flat = by_id[ident]['translation_frozen']
        cuts = []
        for side, anchor in plan:
            assert flat.count(anchor) == 1, (ident, anchor)
            cuts.append(flat.index(anchor) + (len(anchor) if side == 'after' else 0))
        overrides[ident] = with_cuts(flat, cuts)
        origins[ident] = 'final semantic/orphan-symbol review'
    layout = Layout()
    counts = Counter()
    changed = []
    punctuation_errors = []
    short_fragments = []
    reviewed_ids = set()
    for name in ('analysis/layout-review-font-report.json', 'analysis/layout-review-native-report.json'):
        if (ROOT / name).exists():
            reviewed_ids.update(read(name).get('reviewed_ids', []))
    for row in rows:
        old = row['translation_wrapped']
        value = overrides.get(row['id'], old)
        metrics = measure(layout, row, value)
        row['translation_wrapped'] = value
        row['layout_widths_max_across_faces'] = metrics['widths']
        row['layout_final_height_px'] = metrics['height']
        if row['id'] in overrides:
            row['layout_semantic_review'] = origins[row['id']]
            row['wrap_reasons_initial'] = row.pop('wrap_reasons', [])
        counts['lines_' + str(len(metrics['widths']))] += 1
        counts['hanging_punctuation_pages'] += int(metrics['hanging_used'])
        counts['choices_single_line'] += int(row['kind'] == 'choice')
        if old != value:
            changed.append({'id': row['id'], 'before': old, 'after': value, 'origin': origins[row['id']], **metrics})
        for index, line in enumerate(value.split('\n')):
            visible = re.sub('\\[print [^\\]]+\\]', '姓名变量', line)
            visible = TAG.sub('', visible)
            if index and visible and (visible[0] in CLOSE):
                punctuation_errors.append({'id': row['id'], 'line': index, 'text': value})
            meaningful = re.sub('[^一-鿿A-Za-z0-9]', '', visible)
            if len(metrics['widths']) > 1 and len(meaningful) < 3:
                short_fragments.append({'id': row['id'], 'line': index, 'text': value, 'visible': visible})
    assert not punctuation_errors
    snapshot = ROOT / 'analysis/translations-wrapped.pre-final-review.json'
    if not snapshot.exists():
        snapshot.write_bytes(source_blob)
    dump('analysis/translations-wrapped.json', rows)
    dump('analysis/layout-final-review-changes.json', changed)
    dump('analysis/layout-final-leading-punctuation-review.json', punctuation_errors)
    dump('analysis/layout-final-short-fragment-review.json', short_fragments)
    report = {'records': len(rows), 'counts': dict(counts), 'reviewed_override_records': len(overrides), 'changed_from_automatic_layout': len(changed), 'agent_reviewed_unique_ids': len(reviewed_ids), 'frozen_text_equal': True, 'tags_and_macros_preserved': True, 'native_geometry_passed': True, 'native_width': 654, 'native_height': 125, 'line_gap': 11, 'maximum_name_characters': 7, 'line_balance_cost_used': False, 'choice_letter_spacing': 1, 'short_fragment_rows': len(short_fragments), 'leading_punctuation_rows': 0, 'all_four_font_faces_measured': True, 'runtime_tested': False, 'wrapped_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
    dump('analysis/layout-final-summary.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
