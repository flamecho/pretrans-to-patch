"""Freeze user-approved samples and recover this exact baseline's alias alphabet."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a131aa2870 as _ptp_config
from collections import Counter
import importlib.util
import json
import re
from project import *
from inspect_fonts import adapter
from inspect_native_preapproval import native_strings

def extract_native(raw, intake):
    return {r['offset']: r['source'] for r in native_strings(raw, intake['main']['segments'])}

def encode_text(text, mapping):
    return b''.join((mapping[c] if c in mapping else c.encode('cp932') for c in text))

def decode_text(raw, reverse):
    output = []
    at = 0
    while at < len(raw):
        size = 2 if 129 <= raw[at] <= 159 or 224 <= raw[at] <= 252 else 1
        code = raw[at:at + size]
        output.append(reverse[code] if code in reverse else code.decode('cp932'))
        at += size
    return ''.join(output)

def main():
    approved = load(WORK / 'preview-stage.json')
    assert approved['approval'] == 'pending'
    for row in approved['records']:
        assert file_sha(row['parameters']['font']) == row['font_sha256']
        assert file_sha(row['native_candidate_path']) == row['native_candidate_sha256']
    approved['approval'] = 'user approved preview v1: 可以; 2026-12-06'
    save(WORK / 'approved-fonts.json', approved)
    save(REPORT / '字体预览参数与样本_v1_用户确认.json', approved)
    save(WORK / 'approved-font-sources.json', load(WORK / 'candidate-font-sources.json'))
    progress('用户已确认本作v1十字字体预览；已固定三个字体文件、栅格参数及实际样本像素，进入补译、软换行与完整字库制作。')
    original = (WORK / 'original/main.flat').read_bytes()
    current_strings = extract_native(original, load(WORK / 'intake.json'))
    previous = ROOT / _ptp_config.value('input_5133afba15')
    reference = (previous / 'original/main.flat').read_bytes()
    reference_strings = extract_native(reference, load(previous / 'intake.json'))
    prompt_by_source = {reference_strings[at]: value for at, value in adapter.PROMPTS.items()}
    ui_by_source = {reference_strings[at]: value for at, value in adapter.NATIVE_EXTRA_TEXT.items()}
    book_original = dict(adapter.NATIVE_BOOK_TEXT)
    book_by_source = {reference_strings[at]: value for at, value in book_original.items()}
    spec = importlib.util.spec_from_file_location('historical_moratorium_config', ROOT / 'tools/build_tsukikage_moratorium_patch.py')
    historical = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(historical)
    prompt_by_source.update(historical.SYSTEM_TEXT_TRANSLATIONS)
    target_by_source = {**ui_by_source, **prompt_by_source}
    adapter.PROMPTS = {at: target_by_source[text] for at, text in current_strings.items() if text in prompt_by_source}
    adapter.NATIVE_EXTRA_TEXT = {at: target_by_source[text] for at, text in current_strings.items() if text in ui_by_source}
    book_matched = {at: book_by_source[text] for at, text in current_strings.items() if text in book_by_source}
    adapter.NATIVE_BOOK_TEXT = book_matched
    adapter.glossary_entry_titles = lambda: []
    adapter.glossary_term_translations = lambda native: {}
    adapter.SPEAKER_LABELS.update(historical.EXTRA_SPEAKERS)
    adapter.native_utf8_strings = lambda native: extract_native(native, load(WORK / 'intake.json'))
    skipped = (set(adapter.SKIP_SCENARIO) | {'CERO'}) - {'PRG_ROUTE'}
    entries, scripts, targets, _, counts, events = adapter.prepare_translations(WORK / 'original', DATABASE, extra_translations=historical.ROUTE_TRANSLATIONS, skip_scenario=skipped, strict=False)
    needed_scripts = set('冬浦惠')
    for fields in targets.values():
        for text in fields.values():
            needed_scripts.update((c for c in text if not c.isascii()))
    native_base = set()
    for text in (*adapter.PROMPTS.values(), *adapter.NATIVE_EXTRA_TEXT.values()):
        native_base.update((c for c in text if not c.isascii() and (not 983040 <= ord(c) <= 983295)))
    original_table = adapter.read_unicode_table((WORK / 'original/fonts/UNICODE_SJIS.bin').read_bytes())
    baseline_table = adapter.read_unicode_table((WORK / 'baseline/fonts/UNICODE_SJIS.bin').read_bytes())
    assert baseline_table[:len(original_table)] == original_table
    extra = baseline_table[len(original_table):]
    assert [c for c, _ in extra] == [chr(57344 + i) for i in range(len(extra))]
    variants = {'legacy_full_book': book_original, 'book_matched_to_current_source': book_matched, 'no_book': {}}
    attempted = []
    solved = None
    for label, books in variants.items():
        needed = set(needed_scripts) | native_base
        for text in books.values():
            needed.update((c for c in text if not c.isascii() and (not 983040 <= ord(c) <= 983295)))
        row = {'variant': label, 'needed': len(needed), 'aliases': len(extra)}
        attempted.append(row)
        if len(needed) != len(extra):
            continue
        encoding = {c: code for c, (_, code) in zip(sorted(needed), extra)}
        differences = []
        checked = 0
        for script, fields in targets.items():
            baseline = (WORK / 'baseline/scripts' / (script + '.bin')).read_bytes()
            current_rows, error = adapter.disasm(baseline)
            assert error is None
            original_rows = scripts[script][2]
            by_source_offset = {row[0]: (ordinal, current_rows[ordinal]) for ordinal, row in enumerate(original_rows)}
            for (offset, operand), text in fields.items():
                ordinal, current_row = by_source_offset[offset]
                raw = adapter.parse_operand_bytes(baseline, current_row[0], current_row[2])[operand][1]
                checked += 1
                if encode_text(text, encoding) != raw:
                    differences.append({'script': script, 'ordinal': ordinal, 'operand': operand, 'expected': text})
        row['operands_checked'] = checked
        row['different_operands'] = len(differences)
        row['difference_examples'] = differences[:5]
        if not differences:
            solved = (label, needed, encoding)
            break
    save(WORK / 'alias-recovery-attempts.json', attempted)
    assert solved is not None, attempted
    label, needed, encoding = solved
    reverse = {code: c for c, code in encoding.items()}
    statistics = Counter()
    kana = []
    with (WORK / 'source-text-fields.jsonl').open(encoding='utf-8') as source, (WORK / 'text_inventory.jsonl').open('w', encoding='utf-8') as output:
        for line in source:
            row = json.loads(line)
            raw = bytes.fromhex(row.pop('baseline_hex'))
            row['baseline'] = decode_text(raw, reverse)
            row['category'] = 'dialogue' if row['opcode'] in ('0x5a', '0xfc') and row['operand'] == 0 else 'choice' if row['opcode'] == '0x5c' else 'title' if row['opcode'] == '0xf0' else 'other'
            statistics['text_operands'] += 1
            statistics['changed_operands'] += row['changed']
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
            if not row['changed'] and re.search('[\\u3040-\\u30ff]', row['source']):
                kana.append(row)
    save(WORK / 'baseline_aliases.json', {'encoding': {c: code.hex() for c, code in encoding.items()}, 'pua': {pua: c for c, (pua, _) in zip(sorted(needed), extra)}, 'reconstruction_variant': label, 'identity_verified_by_all_historical_target_operands': True, 'validation': attempted[-1]})
    save(WORK / 'historical_text_plan.json', {'targets': {script: [{'offset': off, 'operand': operand, 'text': text} for (off, operand), text in fields.items()] for script, fields in targets.items()}, 'events': events})
    save(WORK / 'unchanged_kana_operands.json', kana)
    save(REPORT / '基线中文编码恢复.json', {'attempts': attempted, 'statistics': dict(statistics), 'donor_match_counts': dict(counts), 'unchanged_kana_operands': len(kana), 'runtime_tested': False})
    progress(f'现有补丁{len(encoding)}字编码映射已恢复，并用全部既有改写字段核对；保存原译文台账，后续排版只增删软换行。')
    print(json.dumps({'attempts': attempted, 'counts': dict(statistics), 'kana': len(kana)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
