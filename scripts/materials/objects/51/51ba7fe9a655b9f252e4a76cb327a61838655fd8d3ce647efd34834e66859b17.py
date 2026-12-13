import collections
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'audit' / 'story_translation_match_audit_20261204.json'
OUTPUT = ROOT / 'audit' / 'story_translation_protection_validation_20261204.json'
PROTECTED_PATTERNS = {'squirrel_interpolation': re.compile('\\$[A-Za-z_][A-Za-z0-9_.]*;'), 'percent_control': re.compile('%(?:[A-Za-z]|\\d+)?'), 'brace_macro': re.compile('\\{[^{}]+\\}'), 'angle_tag': re.compile('<[^<>]+>'), 'backslash_control': re.compile('\\\\[A-Za-z]+')}

def token_counts(text):
    result = {}
    for label, pattern in PROTECTED_PATTERNS.items():
        tokens = collections.Counter(pattern.findall(text))
        if tokens:
            result[label] = dict(sorted(tokens.items()))
    return result

def main():
    raw = SOURCE.read_bytes()
    data = json.loads(raw.decode('utf-8'))
    records = data['proposals']
    mismatches = []
    blank_misses = []
    empty_candidates = []
    non_unique = []
    source_controls = collections.defaultdict(collections.Counter)
    dynamic_name_count = 0
    for record in records:
        source = record['source']
        target = record['target_candidate']
        source_tokens = token_counts(source)
        target_tokens = token_counts(target)
        if source_tokens != target_tokens:
            mismatches.append({'location': record['location'], 'source_tokens': source_tokens, 'target_tokens': target_tokens})
        for label, counts in source_tokens.items():
            source_controls[label].update(counts)
        dynamic_name_count += source.count('$cf.playerName;')
        if not target.strip():
            empty_candidates.append(record['location'])
        if len(record.get('candidate_ids', [])) != 1:
            non_unique.append(record['location'])
    for record in data['missing']:
        if record['source'].strip():
            blank_misses.append({'location': record['location'], 'source': record['source']})
    result = {'title': 'Story and choice translation candidate protection validation', 'generated_utc': datetime.now(timezone.utc).isoformat(), 'input': str(SOURCE.relative_to(ROOT)).replace('\\', '/'), 'input_sha256': hashlib.sha256(raw).hexdigest(), 'translation_api_used': data.get('translation_api_used'), 'source_iso_modified': data.get('source_iso_modified'), 'translation_database_modified': data.get('translation_database_modified'), 'records': len(records), 'summary_from_match_audit': data['summary'], 'checks': {'protected_token_mismatches': len(mismatches), 'protected_token_mismatch_details': mismatches, 'squirrel_interpolation_occurrences': dict(source_controls.get('squirrel_interpolation', collections.Counter())), 'dynamic_player_name_occurrences': dynamic_name_count, 'non_unique_candidate_records': len(non_unique), 'non_unique_candidate_locations': non_unique, 'empty_candidates': len(empty_candidates), 'empty_candidate_locations': empty_candidates, 'missing_records': len(data['missing']), 'nonblank_missing_records': len(blank_misses), 'nonblank_missing_details': blank_misses, 'all_missing_sources_are_blank_placeholders': not blank_misses}, 'validation_passed': not (mismatches or non_unique or empty_candidates or blank_misses)}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}, ensure_ascii=False))
    print(json.dumps(result['checks'], ensure_ascii=False))
    print(f'report={OUTPUT}')
if __name__ == '__main__':
    main()
