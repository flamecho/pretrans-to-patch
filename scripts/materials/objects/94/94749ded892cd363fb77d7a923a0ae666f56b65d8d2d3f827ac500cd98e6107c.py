"""Freeze explicitly authorized content repairs before any wrap-only changes."""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
W = Path(__file__).resolve().parents[1]
A = W / 'audit'
BASE = A / 'story_soft_wrap_plan_20261204_r6.json'
OUT = A / 'story_content_repaired_frozen_20261204_r7.json'
LEDGER = A / 'feedback_content_repair_ledger_20261204_r1.json'
MACRO = '$cf.playerName;'
SPECIAL = _ptp_config.value('special_d14722f73f')

def read(path):
    return json.loads(path.read_text('utf-8-sig'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path, value):
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')

def main():
    base = read(BASE)
    inventory = read(A / 'user_feedback_text_inventory_20261204_r1.json')
    candidates = {x['location']: x for x in inventory['prefixes']}
    donors = {x['location']: x for x in read(A / 'story_translation_match_audit_20261204.json')['proposals']}
    frozen, changes = ([], [])
    counts = Counter()
    specials_used = set()
    for old in base['items']:
        loc = old['location']
        before = old['target'].replace('\n', '')
        target = before
        edits = []
        candidate = candidates.get(loc)
        if candidate and candidate['donor']['lookup_kind'] == 'speaker_body':
            prefix = candidate['prefix']
            assert candidate['target'] == target
            assert candidate['source'].lstrip().startswith(('「', '『', '“'))
            assert candidate['speaker'] and (not candidate['source'].startswith(prefix))
            assert target.startswith(prefix) and target[len(prefix)] in '「『“'
            lookup = candidate['donor']['lookup_source']
            assert not lookup.lstrip().startswith(('「', '『', '“')) and any((q in lookup for q in '「『“'))
            if loc in SPECIAL:
                expected, corrected = SPECIAL[loc]
                assert target == expected
                assert corrected.count(MACRO) == old['source'].count(MACRO)
                target = corrected
                specials_used.add(loc)
                edits.append({'kind': 'duplicate_speaker_and_misbound_dynamic_name', 'prefix': prefix, 'reason': '清除供体名札，并将误绑定在前缀的动态姓名恢复到原文同义句中的姓名位置。'})
            else:
                assert MACRO not in prefix
                target = target[len(prefix):]
                edits.append({'kind': 'duplicate_speaker_prefix', 'prefix': prefix, 'reason': '原生正文以引号起始；译库speaker_body供体额外包含该名札，游戏已有独立姓名显示槽。'})
            counts['removed_duplicate_speaker_prefixes'] += 1
            counts['removed_prefix:' + prefix] += 1
        runs = [{'start': m.start(), 'before': m[0], 'after': '——'} for m in re.finditer('[―—─]+', target) if m[0] != '——']
        if runs:
            target = re.sub('[―—─]+', '——', target)
            edits.append({'kind': 'two_fullwidth_dash_normalization', 'runs': runs, 'reason': '统一为两个U+2014；包括译文中的长音用横线，禁止通过增加到四字掩盖旧字宽错误。'})
            counts['dash_normalized_records'] += 1
            counts['dash_normalized_runs'] += len(runs)
        assert target.count(MACRO) == old['source'].count(MACRO)
        if ':texts[' not in loc:
            assert target == before
        record = {'location': loc, 'source': old['source'], 'target_baseline': target, 'target': target, 'previous_layout': old['target'], 'previous_frozen_body': before, 'source_line_count': old['source_line_count'], 'target_line_count': 1, 'content_repaired': bool(edits), 'content_repairs': edits, 'status': 'content_frozen_pending_wrap' if ':texts[' in loc else 'choice_retained_no_layout_change'}
        for key in ('display_mode', 'width_limit', 'height', 'font_size', 'line_height', 'name_expansion'):
            if key in old:
                record[key] = old[key]
        frozen.append(record)
        if edits:
            changes.append({'location': loc, 'source': old['source'], 'before': before, 'after': target, 'edits': edits, 'donor': donors[loc]})
    assert specials_used == set(SPECIAL)
    assert len(frozen) == 30504 and len({x['location'] for x in frozen}) == 30504
    write(OUT, _ptp_config.value('text_mapping_bb61d76c21'))
    write(LEDGER, {'status': 'PASS', 'date': '2026-12-04', 'frozen': str(OUT), 'frozen_sha256': sha(OUT), 'summary': dict(counts), 'changed_content_records': len(changes), 'dynamic_name_repairs': sorted(specials_used), 'non_speaker_narrative_prefixes_preserved': sum((x['donor']['lookup_kind'] != 'speaker_body' for x in candidates.values())), 'source_iso_or_database_modified': False, 'items': changes})
    print(json.dumps({'status': 'PASS', 'changed_records': len(changes), 'summary': dict(counts), 'frozen': str(OUT)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
