"""Context-reviewed preferred cuts; change soft LF only against frozen wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
import json
import re
import struct
from intake import ROOT, REPORT, save, progress
from build_text_revision import repack_scene, MACRO
from audit_current_text import appended_pool_scb
from _lib import bezel_voltage as B
PREFIXES = _ptp_config.value('text_data_d42be874f4')

def main():
    stage = ROOT / 'text_revision_v1'
    fallback = json.loads((stage / 'wrap_fallback_review.json').read_text('utf-8'))
    ledger = json.loads((stage / 'soft_wrap_ledger.json').read_text('utf-8'))
    metrics = json.loads((ROOT / 'font_full_v3/metrics.json').read_text('utf-8'))

    def measure(text):
        text = MACRO.sub('刘慕容司徒', text)
        pen = right = 0
        for char in text:
            m = metrics[char]
            if m['bbox']:
                right = max(right, pen + m['left'] + m['bbox'][2])
            pen += m['advance']
        return max(right, pen)
    overrides = {}
    for row in PREFIXES.splitlines():
        index, prefix = row.split('\t', 1)
        record = fallback[int(index)]
        text = record['text']
        assert text.startswith(prefix), (index, prefix, text)
        target = prefix + '\n' + text[len(prefix):]
        overrides[record['script'], record['pool_index']] = target
    invalid = []
    for key, text in overrides.items():
        for line in text.split('\n'):
            if measure(line) > 1270:
                invalid.append({'key': key, 'target': text, 'line': line, 'width': measure(line)})
    if invalid:
        save(stage / 'review_override_width_candidates.json', invalid)
        print(json.dumps(invalid, ensure_ascii=False, indent=2))
        return
    data = (stage / 'script.nxonnx32.bea').read_bytes()
    changed_members = {}
    by_script = {}
    for (sid, si), text in overrides.items():
        by_script.setdefault(sid, {})[si] = text
    for member in B.members(data):
        sid = Path(member[0]).stem
        if not member[0].startswith('script/ja/') or sid not in by_script:
            continue
        raw = B.unpack(data, member)
        (before, code, labels), _ = appended_pool_scb(raw)
        new = bytearray(raw)
        index, pool = (struct.unpack_from('<I', raw, 24)[0], struct.unpack_from('<I', raw, 32)[0])
        for si, text in by_script[sid].items():
            assert text.replace('\n', '') == before[si].replace('\n', '')
            struct.pack_into('<I', new, index + 4 + 4 * si, len(new) - pool)
            new.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<I', new, 36, len(new) - pool)
        (after, new_code, new_labels), _ = appended_pool_scb(new)
        assert code == new_code and labels == new_labels
        changed_members[member[0]] = bytes(new)
    destination = ROOT / 'text_revision_v2_reviewed'
    assert not destination.exists()
    destination.mkdir()
    (destination / 'script.nxonnx32.bea').write_bytes(repack_scene(data, changed_members))
    for r in ledger:
        key = (r['script'], r['pool_index'])
        if key in overrides:
            r['wrapped'] = overrides[key]
            r['line_widths_stress'] = [measure(line) for line in r['wrapped'].split('\n')]
            r['boundary_review'] = 'current_model_contextual_review'
    short = [r for r in ledger if any((len(MACRO.sub('夏美', s).strip('「」『』()（）……！？。')) <= 3 for s in r['wrapped'].split('\n')))]
    save(destination / 'soft_wrap_ledger.json', ledger)
    save(destination / 'short_line_review_candidates.json', short)
    save(REPORT / '语义断点人工复核.json', {'reviewed_fallback_boundaries': len(fallback), 'overridden': len(overrides), 'short_line_candidates': len(short), 'flattened_wording_unchanged': True, 'scope': 'soft-LF boundary review only'})
    progress(f'已逐条复核304个省略号/短语断点，定点调整{len(overrides)}处紧密词组、称呼或语气词断行；所有改动仅涉及软换行，重新核对五字姓名展开宽度。')
    print(json.dumps({'output': str(destination), 'reviewed_overrides': len(overrides), 'short_candidates': len(short)}, ensure_ascii=False))
    for i, r in enumerate(short):
        print('SHORT', i, repr(r['wrapped']))
if __name__ == '__main__':
    main()
