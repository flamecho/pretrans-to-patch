"""Match donor wording without consuming native names, emphasis or page controls."""
from __future__ import annotations
import collections
import json
import re
from hyakki_intake import REPORT, progress, save_json, save_jsonl
PRINT = re.compile('\\[print\\s+value="firstname"\\s*\\]', re.I)
F_TAG = re.compile('\\[/?f(?:\\s+[^\\]]+)?\\]', re.I)
TAG = re.compile('\\[[^\\]]+\\]')

def normalize(text: str) -> str:
    return re.sub('\\s+', '', text)

def search_text(text: str) -> str:
    return normalize(F_TAG.sub('', re.sub('\\[br\\]', '', PRINT.sub('憂', text), flags=re.I)))

def main():
    donor = [json.loads(line) for line in (REPORT / 'donor_rows.jsonl').read_text(encoding='utf-8').splitlines()]
    lookup = collections.defaultdict(list)
    for row in donor:
        lookup[normalize(row['source'])].append(row)
    inventory = [json.loads(line) for line in (REPORT / 'text_inventory_candidates.jsonl').read_text(encoding='utf-8').splitlines()]
    result = []
    missing = collections.defaultdict(list)
    emphasis = collections.defaultdict(list)
    ambiguous = []
    for row in inventory:
        if row['kind'] not in ('message', 'choice'):
            continue
        item = {k: v for k, v in row.items() if k not in ('donor_candidates', 'reviewed', 'donor_match_type')}
        source = row['raw_text']
        candidates = lookup.get(search_text(source), [])
        item['match_basis'] = 'exact_text_after_whitespace_br_emphasis_and_temporary_default_name_lookup'
        item['donor_ids'] = [c['id'] for c in candidates]
        translations = list(dict.fromkeys((c['translation'] for c in candidates)))
        item['translation_candidates'] = translations
        item['dynamic_firstname_count'] = len(PRINT.findall(source))
        item['native_emphasis_spans'] = re.findall('\\[f\\s+size="(\\d+)"\\](.*?)\\[/f\\]', source, flags=re.I | re.S)
        if not candidates:
            missing[source].append({k: item[k] for k in ('source', 'member_id', 'line', 'label', 'attrs')})
        elif len(translations) != 1:
            ambiguous.append(item)
        for size, text in item['native_emphasis_spans']:
            emphasis[text].append({'size': int(size), 'file': row['source'], 'line': row['line'], 'source_page': source, 'donor_translation': translations})
        result.append(item)
    save_jsonl(REPORT / 'translation_matched_working.jsonl', result)
    save_json(REPORT / 'translation_missing_working.json', [{'source': source, 'occurrences': occurrences} for source, occurrences in missing.items()])
    save_json(REPORT / 'translation_emphasis_working.json', [{'source': source, 'occurrences': occurrences} for source, occurrences in emphasis.items()])
    save_json(REPORT / 'translation_ambiguous_working.json', ambiguous)
    report = {'records': len(result), 'matched': sum((bool(x['donor_ids']) for x in result)), 'unmatched': sum((not x['donor_ids'] for x in result)), 'unmatched_unique': len(missing), 'ambiguous_records': len(ambiguous), 'emphasis_unique': len(emphasis), 'dynamic_name_records': sum((x['dynamic_firstname_count'] > 0 for x in result)), 'reviewed': False, 'frozen': False}
    save_json(REPORT / 'translation_preparation_summary.json', report)
    progress(f"按空白/显式br/字号标签及临时默认名恢复匹配，{report['matched']}/{report['records']}条有候选；仍需直接补译{report['unmatched_unique']}种原文，并审阅{report['emphasis_unique']}种字号强调片段及动态姓名还原。未冻结或写回译文。")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
