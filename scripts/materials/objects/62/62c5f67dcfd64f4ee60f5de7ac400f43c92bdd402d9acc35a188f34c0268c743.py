"""Reviewed complete phrase boundaries, indexed by original stable ordinals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_52c55449f6'))
from wrap_common import *
from plan_23_character_wraps import count_glyphs, fits, get_cuts, protected_positions
from review_layout import valid_cut
import gzip
PREFIXES = _ptp_config.value('prefixes_7392c4e3a0')

def main():
    rows = json.loads(gzip.decompress((WORK / 'baseline-pages.json.gz').read_bytes()))
    by_id = {r['ordinal']: r for r in rows}
    decisions = {}
    errors = []
    for ordinal, prefixes in PREFIXES.items():
        row = by_id[ordinal]
        remaining = row['frozen']
        lines = []
        for prefix in prefixes:
            assert remaining.startswith(prefix), (ordinal, prefix, remaining)
            remaining = remaining[len(prefix):]
            lines.append(prefix)
        if remaining:
            lines.append(remaining)
        target = '\\'.join(lines)
        if len(lines) > 3 or not all((fits(line) for line in lines)):
            errors.append((ordinal, [(count_glyphs(line), line) for line in lines]))
        assert target.replace('\\', '') == row['frozen']
        for cut in get_cuts(target):
            assert valid_cut(row['frozen'], cut), (ordinal, cut, target)
        decisions[row['frozen']] = target
    if errors:
        print(json.dumps(errors, ensure_ascii=False, indent=2))
        raise ValueError(f'{len(errors)} reviewed rows exceed the23-glyph or three-row cap')
    exports = []
    for row in rows:
        if row['frozen'] in decisions:
            target = decisions[row['frozen']]
            exports.append({'ordinal': row['ordinal'], 'file': row['file'], 'message_index': row['message_index'], 'frozen': row['frozen'], 'target': target, 'reason': '按整句语义复核，标点优先；标点无法在23字/三行内合理分行时，使用完整短语边界，接受不等行长。', 'contextually_reviewed': True})
    save(WORK / 'reviewed-23-overrides.json', exports)
    print(json.dumps({'unique_reviewed': len(decisions), 'exported_pages': len(exports)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
