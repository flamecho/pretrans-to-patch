"""Classify remaining carriers and freeze candidates for contextual review."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a131aa2870 as _ptp_config
from collections import Counter, defaultdict
import importlib.util
import json
import re
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from project import *
from inspect_fonts import adapter

def normalized(text):
    return re.sub('\\s+', '', text).strip('\x01\x02\x03\x04\x05\x06\x07\x08\x10')

def main():
    original = (WORK / 'original/main.flat').read_bytes()
    baseline = (WORK / 'baseline/main.flat').read_bytes()
    aliases = load(WORK / 'baseline_aliases.json')['pua']
    previous = ROOT / _ptp_config.value('input_dcd5c73d7b')
    donor = defaultdict(set)
    for source, text in adapter.load_translations(DATABASE).items():
        donor[normalized(source)].add((text, 'current supplied SQLite; declared unproofread MT'))
        if len(source) > 2 and (source[0], source[-1]) in [('「', '」'), ('【', '】'), ('[', ']')]:
            donor[normalized(source[1:-1])].add((text, 'current SQLite bracket-normalized candidate'))
    prior_native = {r['text']: r['translation'] for r in load(previous / 'supplement-native-frozen.json')}
    spec = importlib.util.spec_from_file_location('previous_reviewed_exact_ui', previous / 'supplement_text.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    prior_native.update(module.MANUAL)
    ref_map = defaultdict(list)
    words = struct.unpack_from(f'<{adapter.NATIVE_CODE_SIZE // 4}I', original)
    for index, word in enumerate(words):
        if word & 259981312 != 85917696:
            continue
        literal = index * 4 + 8 + (word & 4095 if word & 1 << 23 else -(word & 4095))
        if not 0 <= literal <= len(original) - 4:
            continue
        register = word >> 12 & 15
        relative = struct.unpack_from('<I', original, literal)[0]
        for later in range(index + 1, min(index + 42, len(words))):
            op = words[later]
            if op >> 16 & 15 == 15 and op & 15 == register and (op & 267325424 in (9371648, 126812160, 127860736)):
                ref_map[later * 4 + 8 + relative & 4294967295].append(later * 4)
    native_rows = []
    for row in load(WORK / 'native-string-candidates.json'):
        at = row['offset']
        source = row['source']
        old_end = original.index(0, at)
        after_end = baseline.index(0, at)
        raw_after = baseline[at:after_end]
        text = ''.join((aliases.get(c, c) for c in adapter.decode_native_bytes(raw_after)))
        changed = original[at:old_end] != raw_after
        refs = [hex(r) for r in ref_map.get(at, [])]
        pointer_refs = [hex(m.start()) for m in re.finditer(re.escape(struct.pack('<I', at)), original) if m.start() >= adapter.NATIVE_CODE_SIZE and m.start() % 4 == 0]
        if len(source) == 1 and (not changed) and (not refs) and (at < 786432):
            category = 'name-entry selectable character; preserve'
        elif source.startswith('texture :'):
            category = 'developer diagnostic; preserve'
        elif source.startswith('、。，．・：；？！'):
            category = 'line-breaking prohibition table; preserve'
        elif row['contains_non_utf8_byte_tokens'] and any((983040 <= ord(c) <= 983295 for c in source[3:])):
            category = 'binary or mixed candidate; inspect separately'
        else:
            category = 'text display candidate'
        candidates = sorted(donor.get(normalized(source), set()))
        if changed:
            choice, provenance = (text, 'exact current baseline; existing wording frozen')
        elif len({r[0] for r in candidates}) == 1:
            choice, provenance = (candidates[0][0], candidates[0][1])
        elif source in prior_native:
            choice, provenance = (prior_native[source], 'same exact Japanese string in previously reviewed UI; reviewed for current context')
        else:
            choice, provenance = (None, None)
        native_rows.append({**row, 'baseline': text, 'baseline_changed': changed, 'category': category, 'direct_refs': refs, 'pointer_refs': pointer_refs, 'candidates': candidates, 'proposed': choice, 'provenance': provenance})
    save(WORK / 'native-review-plan.json', native_rows)
    changed_by_source = defaultdict(set)
    fields = []
    with (WORK / 'text_inventory.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            fields.append(row)
            if row['changed']:
                changed_by_source[row['source']].add(row['baseline'])
    unusual = [r for r in fields if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', r['source']) and r['opcode'] not in ('0xfd', '0x5a', '0xfc', '0x5c', '0xf0', '0x132')]
    missing = []
    for row in fields:
        if not row['changed'] and row['opcode'] in ('0x5a', '0xfc', '0x5c', '0xf0'):
            if not re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', row['source']):
                continue
            matches = sorted(changed_by_source.get(row['source'], set()))
            missing.append({**row, 'same_title_source_matches': matches})
    save(WORK / 'script-visible-unmodified.json', missing)
    save(WORK / 'script-unusual-fields.json', unusual)
    save(WORK / 'native-reference-leads.json', {hex(k): [hex(v) for v in vlist] for k, vlist in ref_map.items()})
    unresolved = [r for r in native_rows if r['category'] == 'text display candidate' and r['proposed'] is None]
    save(WORK / 'native-needs-direct-review.json', unresolved)
    result = {'native_categories': dict(Counter((r['category'] for r in native_rows))), 'native_existing_translated': sum((r['baseline_changed'] for r in native_rows)), 'native_new_review_candidates': sum((not r['baseline_changed'] and r['category'] == 'text display candidate' for r in native_rows)), 'native_unresolved': len(unresolved), 'script_unusual': unusual, 'unchanged_display_by_script': dict(Counter((r['script'] for r in missing))), 'unchanged_display_exact_other_match': sum((len(r['same_title_source_matches']) == 1 for r in missing))}
    save(REPORT / '补译范围候选盘点.json', result)
    print(json.dumps(result, ensure_ascii=False))
    print('NATIVE UNRESOLVED')
    for row in unresolved:
        print(row['offset_hex'], repr(row['source']))
    print('SCRIPT SAMPLES')
    for name in sorted({r['script'] for r in missing}):
        examples = [r for r in missing if r['script'] == name][:10]
        print(name, json.dumps(examples, ensure_ascii=False))
if __name__ == '__main__':
    main()
