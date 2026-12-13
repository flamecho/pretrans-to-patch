"""Restore reviewed native emphasis/name macros before freezing patch wording."""
from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import collections
import json
import re
from hyakki_intake import REPORT, WORK, progress, save_json, save_jsonl, sha256
from hyakki_translation_prepare import PRINT, F_TAG, normalize, search_text
SOURCE_DIR = WORK / 'sources'
NAME_MACRO = '[print value="firstname"]'

def clean_soft(text: str) -> str:
    return re.sub('\\[br\\]|[\\r\\n]', '', text, flags=re.I)

def main():
    missing = json.loads((REPORT / 'translation_missing_working.json').read_text(encoding='utf-8'))
    supplements = {}
    supplement_ids = {}
    for path in sorted(SOURCE_DIR.glob('supplement_*.json')):
        for key, target in json.loads(path.read_text(encoding='utf-8')).items():
            index = int(key)
            assert index not in supplement_ids
            source = missing[index]['source']
            supplements[source] = target
            supplement_ids[index] = target
    assert set(supplement_ids) == set(range(len(missing)))
    save_json(REPORT / 'direct_supplement_translations.json', [{'source': x['source'], 'translation': supplement_ids[i], 'source_index': i, 'occurrences': x['occurrences'], 'provenance': 'Direct translation by current assistant; no external translation API.'} for i, x in enumerate(missing)])
    emphasis = json.loads((REPORT / 'translation_emphasis_working.json').read_text(encoding='utf-8'))
    index_by_phrase = {row['source']: i for i, row in enumerate(emphasis)}
    selections = json.loads((SOURCE_DIR / 'emphasis_targets.json').read_text(encoding='utf-8'))
    corrections = _ptp_config.value('corrections_797013b2a0')
    contextual_fixes = _ptp_config.value('contextual_fixes_f570b54b7a')
    rows = [json.loads(line) for line in (REPORT / 'translation_matched_working.jsonl').read_text(encoding='utf-8').splitlines()]
    pending = []
    output = []
    correction_ledger = []
    name_ledger = []
    manual = {}
    manual_path = SOURCE_DIR / 'control_occurrence_overrides.json'
    if manual_path.exists():
        manual = json.loads(manual_path.read_text(encoding='utf-8'))
    for row in rows:
        source = row['raw_text']
        identity = f"{row['member_id']}:{row['line']}:{row['kind']}"
        item = {'identity': identity, 'file': row['source'], 'member_id': row['member_id'], 'line': row['line'], 'kind': row['kind'], 'source': source, 'attrs': row['attrs'], 'label': row['label'], 'donor_ids': row['donor_ids']}
        if source in supplements:
            target = supplements[source]
            item['provenance'] = 'direct_supplement'
        else:
            assert len(row['translation_candidates']) == 1
            target = row['translation_candidates'][0]
            item['provenance'] = 'supplied_database_rengong_unproofread_machine_translation'
            original_target = target
            for donor_id in row['donor_ids']:
                if donor_id in corrections:
                    target = corrections[donor_id]
            for size, phrase in row['native_emphasis_spans']:
                idx = index_by_phrase[phrase]
                if idx in contextual_fixes:
                    target = contextual_fixes[idx]
            if target != original_target:
                correction_ledger.append({'identity': identity, 'source': source, 'donor_ids': row['donor_ids'], 'before': original_target, 'after': target, 'reason': 'Source-based correction: omitted translation, mojibake, or clear semantic error.'})
            count = row['dynamic_firstname_count']
            if count:
                candidates = [m.start() for m in re.finditer('忧|憂', target) if not (m.start() and target[m.start() - 1] in '担無无隐隱') and (not (m.start() + 1 < len(target) and target[m.start() + 1] in '虑慮愁郁鬱伤傷患惧懼'))]
                if len(candidates) != count:
                    pending.append({**item, 'target': target, 'issue': 'name_occurrence_count', 'expected': count, 'candidates': candidates})
                else:
                    for position in reversed(candidates):
                        target = target[:position] + NAME_MACRO + target[position + 1:]
                    name_ledger.append({'identity': identity, 'source_count': count, 'replaced_positions': candidates})
            spans = []
            if row['native_emphasis_spans']:
                for position, (size, phrase) in enumerate(row['native_emphasis_spans']):
                    idx = index_by_phrase[phrase]
                    if identity in manual:
                        selected = manual[identity][position]
                    elif search_text(source) == search_text(phrase):
                        selected = target
                    else:
                        selected = selections.get(str(idx))
                    if not selected:
                        pending.append({**item, 'target': target, 'issue': 'missing_emphasis_selection', 'emphasis_index': idx, 'phrase': phrase})
                        continue
                    starts = [m.start() for m in re.finditer(re.escape(selected), target) if not any((max(m.start(), a) < min(m.start() + len(selected), b) for a, b, _ in spans))]
                    if len(starts) != 1:
                        pending.append({**item, 'target': target, 'issue': 'emphasis_not_unique', 'emphasis_index': idx, 'phrase': phrase, 'selection': selected, 'candidates': starts})
                        continue
                    start = starts[0]
                    spans.append((start, start + len(selected), size))
                for start, end, size in sorted(spans, reverse=True):
                    target = target[:start] + f'[f size="{size}"]' + target[start:end] + '[/f]' + target[end:]
        if identity in manual and isinstance(manual[identity], dict) and ('target' in manual[identity]):
            target = manual[identity]['target']
        target = clean_soft(target)
        item['translation'] = target
        if len(PRINT.findall(target)) != len(PRINT.findall(source)):
            pending.append({**item, 'issue': 'final_name_macro_count_mismatch'})
        native_f = re.findall('\\[/?f(?:\\s+[^\\]]+)?\\]', source, flags=re.I)
        target_f = re.findall('\\[/?f(?:\\s+[^\\]]+)?\\]', target, flags=re.I)
        if native_f != target_f:
            pending.append({**item, 'issue': 'final_emphasis_control_mismatch', 'expected': native_f, 'actual': target_f})
        item['wording_sha256'] = sha256(target.encode('utf-8'))
        output.append(item)
    save_jsonl(REPORT / 'translation_wording_prepared.jsonl', output)
    save_json(REPORT / 'translation_control_review_pending.json', pending)
    save_json(REPORT / 'donor_source_based_corrections.json', correction_ledger)
    save_json(REPORT / 'dynamic_name_restore_ledger.json', name_ledger)
    summary = {'records': len(output), 'direct_unique': len(supplements), 'direct_occurrences': sum((x['provenance'] == 'direct_supplement' for x in output)), 'restored_name_records': len(name_ledger), 'source_based_donor_corrections': len(correction_ledger), 'pending_control_reviews': len(pending), 'wording_frozen': False}
    save_json(REPORT / 'translation_control_preparation_summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for row in pending[:70]:
        print(json.dumps(row, ensure_ascii=False))
if __name__ == '__main__':
    main()
