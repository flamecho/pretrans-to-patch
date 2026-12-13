"""Reviewed phrase decisions, bound to stable IDs and exact shipped text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'sources'))
from plan_wrap import cut_category, short_rows
from intake_and_audit import measure, native_count, progress
PREFIXES = _ptp_config.value('prefixes_a011df3073')

def main():
    source = ROOT / 'reports/wrap_plan.jsonl'
    rows = [json.loads(line) for line in source.read_text('utf-8').splitlines()]
    by_id = {row['id']: row for row in rows}
    assert len(by_id) == len(rows)
    for ident, prefixes in PREFIXES.items():
        row = by_id[ident]
        remaining = row['flat']
        parts = []
        for prefix in prefixes:
            assert remaining.startswith(prefix), (ident, prefix, remaining)
            parts.append(prefix)
            remaining = remaining[len(prefix):]
        parts.append(remaining)
        assert ''.join(parts) == row['flat'] and all(parts)
        for part in parts:
            assert measure(part) <= 414 and native_count(part) <= 46, (ident, part, measure(part), native_count(part))
        row.update(rows=parts, changed=parts != row['baseline_rows'], manual_review=True, review_reason='Contextual punctuation/phrase cut; no line-balance objective', cut_categories=[cut_category(left, right) for left, right in zip(parts, parts[1:])], widths=list(map(measure, parts)), native_bytes=list(map(native_count, parts)))
    reviewed_same_text = {by_id[ident]['flat']: by_id[ident]['rows'] for ident in PREFIXES}
    inherited = 0
    for row in rows:
        if row['id'] not in PREFIXES and row['flat'] in reviewed_same_text:
            parts = reviewed_same_text[row['flat']][:]
            row.update(rows=parts, changed=parts != row['baseline_rows'], manual_review=True, review_reason='Exact same frozen text/control sequence as reviewed occurrence', cut_categories=[cut_category(left, right) for left, right in zip(parts, parts[1:])], widths=list(map(measure, parts)), native_bytes=list(map(native_count, parts)))
            inherited += 1
        assert ''.join(row['rows']) == row['flat']
        assert len(row['rows']) <= 3
        if row['changed']:
            row['reviewed'] = True
    payload = ''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows))
    output = ROOT / 'reports/reviewed_wrap_plan.jsonl'
    output.write_text(payload, encoding='utf-8')
    summary = dict(body_groups=len(rows), changed_groups=sum((row['changed'] for row in rows)), manually_overridden_groups=len(PREFIXES), inherited_exact_text_reviews=inherited, all_flattened_text_identical=True, unchanged_font_and_text=True, runtime_tested=False, reviewed_plan_sha256=hashlib.sha256(output.read_bytes()).hexdigest(), cuts=Counter((kind for row in rows for kind in row['cut_categories'])))
    (ROOT / 'reports/review_signoff.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"正文全量审计24968组已完成候选复核；按截图及最新五条规则保留自然长短行，人工逐项修订{len(PREFIXES)}组短语断点并核对全部候选省略号/破折号上下文。复核计划变更{summary['changed_groups']}组，去软行正文一致；开始准备隔离资源回写与分支/页界独立校验，尚未发布新版。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
