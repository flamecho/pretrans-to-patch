"""Stable, version-specific human translation ledger, before visual reflow."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_62ffe8f04c as _ptp_config
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from story_intake import ROOT, SOFT, MACRO, candidates, load
NEAR = _ptp_config.value('near_6889a65f12')
NAME_FIXES = _ptp_config.value('name_fixes_5806b5ced1')

def macro_counts(s):
    return collections.Counter(MACRO.findall(s))

def restore_names(source, target):
    source_counts = macro_counts(source)
    if not source_counts:
        return target
    for macro, default in (('<param=familyName>', '亚麻乃'), ('<param=Name>', '雏')):
        if source_counts[macro]:
            assert target.count(default) == source_counts[macro], (source, target, macro)
            target = target.replace(default, macro)
    assert macro_counts(target) == source_counts
    return target

def main():
    story, db, defaults, exact, clean = load()
    by_id = {r[0]: r for r in db}
    ledger = []
    totals = collections.Counter()
    manual = []
    for row in story:
        method, matches = candidates(row, defaults, exact, clean)
        key = (row['pid'], row['row'])
        note = ''
        if method == 'unmatched':
            rid, note = NEAR[key]
            matches = [by_id[rid]]
            method = 'context_verified_source_typo'
        targets = {r[2] for r in matches}
        assert len(targets) == 1, (key, matches)
        original_target = next(iter(targets))
        target = SOFT.sub('', original_target)
        if key in NAME_FIXES:
            target = NAME_FIXES[key]
            note = (note + '; ' if note else '') + '逐条恢复姓名宏；按日文语义处理代称/重复/昵称'
            if key == (3054, 739):
                note += '；修正疼爱者与被疼爱者颠倒'
            if key == (3211, 376):
                note += '；修正見返す的回看误译'
            manual.append(key)
        else:
            target = restore_names(row['source'], target)
        assert macro_counts(row['source']) == macro_counts(target), key
        record = dict(row)
        record.pop('language_cells')
        record.update(target_flat=target, db_ids=[r[0] for r in matches], db_sources=list(dict.fromkeys((r[1] for r in matches))), db_target=original_target, method=method, note=note)
        ledger.append(record)
        totals[method] += 1
    assert len(ledger) == 55183 and set(manual) == set(NAME_FIXES)
    out = ROOT / 'story_ledger.jsonl'
    out.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in ledger)), encoding='utf8')
    (ROOT / 'story_ledger_status.json').write_text(json.dumps(dict(status='matched_not_yet_wrapped_or_built', entries=len(ledger), counts=totals, verified_near_rows=6, name_macro_manual_rows=manual, macro_source_counts=sum((macro_counts(x['source']) for x in ledger), collections.Counter()), sha256=hashlib.sha256(out.read_bytes()).hexdigest()), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Ledger', len(ledger), dict(totals), 'manual macro rows', len(manual))
if __name__ == '__main__':
    main()
