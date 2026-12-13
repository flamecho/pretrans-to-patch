"""Finish explicit term/character supplements, then close two LF-only defects."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
import json
import re
import struct
from intake import ROOT, REPORT, progress, save
from build_text_revision import MACRO, repack_scene
from audit_current_text import appended_pool_scb
from _lib import bezel_voltage as B
SIMPLIFIED = str.maketrans('內門開會裡這時東滅頭們實現願須記見', '内门开会里这时东灭头们实现愿须记见')

def main():
    stage = ROOT / 'text_revision_v2_reviewed'
    output = ROOT / 'text_revision_v3_final'
    assert not output.exists()
    metrics = json.loads((ROOT / 'font_full_v3/metrics.json').read_text(encoding='utf-8'))
    records = [json.loads(line) for line in (ROOT / 'current_display_records.jsonl').read_text(encoding='utf-8').splitlines()]
    ledger = json.loads((stage / 'soft_wrap_ledger.json').read_text(encoding='utf-8'))
    existing = json.loads((ROOT / 'text_revision_v1/translation_supplements.json').read_text(encoding='utf-8'))
    by_key = {(r['script'], r['pool_index']): r for r in ledger}
    initial_body_changes = {(r['script'], r['pool_index']): r for r in existing if 'script' in r}
    replacements = {}
    late = []
    for record in records:
        if record['kind'] != 'body':
            continue
        key = (record['script'], record['pool_index'])
        previous = initial_body_changes.get(key, {}).get('target', record['current'])
        target = previous.replace('掟律', '戒律').replace('掟', '戒律').replace('王様', '国王').translate(SIMPLIFIED)
        if target == previous:
            continue
        assert key not in initial_body_changes, 'Inspect overlapping content corrections'
        assert MACRO.findall(target) == MACRO.findall(record['original'])
        classification = 'Japanese_term_supplement' if '掟' in previous or '王様' in previous else 'reviewed_simplified_character_correction'
        late.append({'surface': 'body', 'script': record['script'], 'pool_index': record['pool_index'], 'source': record['original'], 'previous': previous, 'target': target, 'classification': classification, 'reason': 'Context-checked residual Japanese term or unambiguous traditional form. 覆 is deliberately retained in the covering/overlaying sense.', 'provenance': 'current_model_contextual_supplement_and_character_review'})
        old_wrapped = by_key[key]['wrapped'] if key in by_key else previous
        new_wrapped = old_wrapped.replace('掟律', '戒律').replace('掟', '戒律').replace('王様', '国王').translate(SIMPLIFIED)
        assert new_wrapped.replace('\n', '') == target
        replacements[key] = new_wrapped
        if key in by_key:
            by_key[key]['frozen'] = target
            by_key[key]['wrapped'] = new_wrapped
        else:
            assert '\n' not in new_wrapped
    assert len(late) == 33
    assert sum((r['classification'] == 'Japanese_term_supplement' for r in late)) == 17
    extra_cuts = {('130401081', 955): '仿佛永恒般漫长', ('130601011', 684): '听起来就像在说'}
    for key, anchor in extra_cuts.items():
        row = by_key[key]
        text = row['frozen']
        assert text.count(anchor) == 1
        position = text.index(anchor)
        wrapped = text[:position] + '\n' + text[position:]
        assert wrapped.replace('\n', '') == text
        row['wrapped'] = wrapped
        row['boundary_review'] = 'trailing-space-only-row or closing-ASCII-quote correction; LF only'
        replacements[key] = wrapped

    def width(text):
        pen = right = 0
        for char in MACRO.sub('刘慕容司徒', text):
            metric = metrics[char]
            if metric['bbox']:
                right = max(right, pen + metric['left'] + metric['bbox'][2])
            pen += metric['advance']
        return max(right, pen)
    invalid = []
    for key, wrapped in replacements.items():
        for line in wrapped.split('\n'):
            if not line.strip() or width(line) > 1270:
                invalid.append({'script': key[0], 'pool_index': key[1], 'wrapped': wrapped, 'width': width(line)})
    if invalid:
        save(ROOT / 'late_text_width_review.json', invalid)
        raise AssertionError(invalid)
    data = (stage / 'script.nxonnx32.bea').read_bytes()
    groups = {}
    for (script, index), text in replacements.items():
        groups.setdefault(script, {})[index] = text
    changed_members = {}
    for member in B.members(data):
        script = Path(member[0]).stem
        if not member[0].startswith('script/ja/') or script not in groups:
            continue
        raw = B.unpack(data, member)
        (before, commands, labels), _ = appended_pool_scb(raw)
        new = bytearray(raw)
        index, pool = (struct.unpack_from('<I', raw, 24)[0], struct.unpack_from('<I', raw, 32)[0])
        for slot, text in groups[script].items():
            struct.pack_into('<I', new, index + 4 + slot * 4, len(new) - pool)
            new.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<I', new, 36, len(new) - pool)
        (after, new_commands, new_labels), _ = appended_pool_scb(bytes(new))
        assert commands == new_commands and labels == new_labels
        assert all((a == groups[script].get(i, b) for i, (b, a) in enumerate(zip(before, after))))
        changed_members[member[0]] = bytes(new)
    output.mkdir()
    (output / 'script.nxonnx32.bea').write_bytes(repack_scene(data, changed_members))
    for row in ledger:
        assert row['wrapped'].replace('\n', '') == row['frozen']
        row['line_widths_stress'] = [width(line) for line in row['wrapped'].split('\n')]
        assert all((line.strip() for line in row['wrapped'].split('\n')))
        assert all((value <= 1270 for value in row['line_widths_stress']))
    save(output / 'soft_wrap_ledger.json', ledger)
    save(output / 'translation_supplements.json', existing + late)
    save(output / 'late_content_supplements.json', late)
    save(REPORT / '残留日文术语与简体修正.json', {'fields': len(late), 'Japanese_term_fields': 17, 'simplified_character_fields': 16, 'opencc_candidates_reviewed': 31, 'rejected_contextually_wrong_conversion': '覆 -> 复', 'wording_frozen_separately_from_layout': True, 'extra_lf_only_boundary_fixes': 2, 'total_supplement_or_correction_fields': len(existing + late), 'runtime_tested': False})
    progress(_ptp_config.value('text_data_f8e5bf1c0c'))
    print(json.dumps({'status': 'PASS', 'late_content_fields': len(late), 'total_supplement_fields': len(existing + late), 'output': str(output)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
