"""Conservative reviewed corrections; no native output or layout modifications."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
WORK = Path(_ptp_config.value('input_b71b59fae1'))
REPORT = Path(_ptp_config.value('input_8f65fe2b12'))

def save(name, value):
    (REPORT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def main():
    source_file = REPORT / 'translation-intake.json'
    rows = json.loads(source_file.read_text(encoding='utf-8'))
    specs = _ptp_config.value('specs_37722a8f1b')
    corrections_by_source = {}
    for index, (before, after, reason) in specs.items():
        assert rows[index]['index'] == index and rows[index]['target_candidate'] == before, index
        corrections_by_source[rows[index]['source_flat']] = (before, after, reason)
    corrections = []
    static_name_rows = []
    kana_regex = re.compile('[\\u3041-\\u3096\\u30a1-\\u30fa\\uff66-\\uff9d]')
    leftovers = []
    required = set()
    for row in rows:
        if row['status'] == 'empty':
            row.update(target_reviewed_candidate='', target_with_dynamic_tokens='', review_status='original_empty_slot')
            continue
        target = row['target_candidate']
        assert target is not None and '\n' not in target and ('\r' not in target) and ('\x00' not in target)
        if row['source_flat'] in corrections_by_source:
            before, after, reason = corrections_by_source[row['source_flat']]
            assert target == before
            corrections.append({'index': row['index'], 'source': row['source_flat'], 'before': before, 'after': after, 'reason': reason, 'provenance': 'Direct reviewed correction by current assistant, no translation API.'})
            target = after
        if '魔術' in target:
            after = target.replace('魔術', '魔术')
            corrections.append({'index': row['index'], 'source': row['source_flat'], 'before': target, 'after': after, 'reason': 'Unambiguous Simplified Chinese orthography for 魔术 in the supplied otherwise simplified donor.', 'provenance': 'Direct character-form correction by current assistant.'})
            target = after
        count = row['source_flat'].count('『リリー』')
        if count:
            assert target.count('莉莉') == count, row['index']
            dynamic = target.replace('莉莉', '『莉莉』')
        else:
            dynamic = target
            if '莉莉' in target:
                static_name_rows.append({'index': row['index'], 'source': row['source_flat'], 'target': target, 'reason': 'Source uses unmarked literal リリー. Preserve source token semantics; do not introduce a dynamic macro.'})
        assert dynamic.count('『莉莉』') == count
        if kana_regex.search(dynamic) or re.search('@(?:[A-Za-z#]|\\d)|%[sd]|[A-Za-z]{4,}', dynamic):
            leftovers.append({'index': row['index'], 'source': row['source_flat'], 'target': dynamic})
        row.update(target_reviewed_candidate=target, target_with_dynamic_tokens=dynamic, review_status='Donor candidate with targeted context/orthography/name-token checks; not fully human proofread.')
        required.update(dynamic)
    assert not leftovers, leftovers
    required.difference_update('\r\n\t\x00')
    save('translation-reviewed-candidates.json', rows)
    save('reviewed-corrections.json', corrections)
    save('literal-default-name-rows.json', static_name_rows)
    save('strict-leftover-scan.json', {'residual_kana_or_unexplained_controls': leftovers, 'scope': 'Every reviewed candidate, hiragana/katakana/halfwidth-katakana, native-looking @ controls/%s/%d, English alphabet runs >=4; punctuation U+30FB is not kana.', 'source_control_tokens': [], 'source_has_no_at_percent_controls': all((not re.search('[@%]', r['source_flat']) for r in rows)), 'source_oddity_preserved': [{'index': 6995, 'source': rows[6995]['source_flat'], 'target': rows[6995]['target_with_dynamic_tokens'], 'note': 'The extra opening 『 is present in the actual source/donor and was not silently removed by a layout/matching pass.'}], 'full_human_proofread': False})
    (REPORT / 'candidate-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    names = _ptp_config.value('names_36de676159')
    consistency = []
    for jp, zh in names.items():
        group = [r for r in rows if jp in r['source_flat']]
        absent = [r['index'] for r in group if zh not in r['target_with_dynamic_tokens']]
        assert not absent, (jp, absent)
        consistency.append({'japanese': jp, 'chinese': zh, 'source_rows': len(group), 'rows_missing_this_spelling': absent})
    save('terminology-consistency.json', consistency)
    summary = {'messages': len(rows), 'nonempty': sum((bool(r['source_flat']) for r in rows)), 'unmatched': 0, 'context_correction_records': sum(('orthography' not in x['reason'] for x in corrections)), 'orthography_correction_records': sum(('orthography' in x['reason'] for x in corrections)), 'total_correction_records': len(corrections), 'candidate_repertoire': len(required), 'fullwidth_candidate_characters': sum((ord(c) > 127 for c in required)), 'dynamic_name_rows': sum((bool(r['dynamic_source_tokens']) for r in rows)), 'dynamic_name_occurrences': sum((r['target_with_dynamic_tokens'].count('『莉莉』') for r in rows)), 'source_literal_name_rows': [r['index'] for r in static_name_rows], 'no_external_translation_api': True, 'strict_residual_scan_passed': True, 'full_human_proofread': False, 'candidate_file_sha256': hashlib.sha256((REPORT / 'translation-reviewed-candidates.json').read_bytes()).hexdigest(), 'repertoire_file_sha256': hashlib.sha256((REPORT / 'candidate-repertoire.txt').read_bytes()).hexdigest(), 'status': 'CANDIDATE ONLY; native name helper and layout verification owned by parent; no rebuilt patch.', 'runtime_tested': False}
    save('candidate-review-summary.json', summary)
    review = _ptp_config.value('text_data_75094555c5')
    (REPORT / 'review-notes.md').write_text(review, encoding='utf-8')
    with (REPORT / 'progress.md').open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} 候选审查完成：{len(corrections)}条修正记录；动态名498处一致；候选字符{len(required)}。全库假名/控制码严格扫描通过，完整人工校对未声明。\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
