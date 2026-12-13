from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_6edef3fb0d'))
import gstl_native
WORK = Path(_ptp_config.value('input_c9e6ef8972'))
SYSTEM_DB = WORK / 'unpacked' / 'patched_system' / 'DATABASE'
EDITS = _ptp_config.value('edits_1c6dfd9729')
EXPECTED_BEFORE = _ptp_config.value('expected_before_2b432b9cc6')

def main() -> None:
    audit = []
    for filename, file_edits in EDITS.items():
        path = SYSTEM_DB / filename
        before = path.read_bytes()
        parsed = gstl_native.read(before)
        by_key = {row['key']: row for row in parsed['rows']}
        for key, expected in file_edits.items():
            row = by_key[key]
            actual = row['value']
            if actual != EXPECTED_BEFORE[filename, key]:
                raise AssertionError(f'Unexpected input for {filename}:{key}: {actual!r}')
            audit.append({'file': filename, 'index': row['index'], 'id': row['id'], 'key': key, 'before': actual, 'after': expected, 'before_explicit_breaks': actual.count('#n'), 'after_explicit_breaks': expected.count('#n')})
        output, changed = gstl_native.rewrite(before, file_edits)
        if set(changed) != set(file_edits):
            raise AssertionError(f'Unexpected changed rows in {filename}: {changed}')
        check = gstl_native.read(output)
        for original_row, final_row in zip(parsed['rows'], check['rows']):
            if (original_row['index'], original_row['id'], original_row['key'], original_row['key_offset']) != (final_row['index'], final_row['id'], final_row['key'], final_row['key_offset']):
                raise AssertionError(f'GSTR identity changed in {filename}')
            if original_row['key'] not in file_edits and original_row != final_row:
                raise AssertionError(f"Untargeted row changed in {filename}:{original_row['key']}")
            expected_value = file_edits.get(original_row['key'], original_row['value'])
            if final_row['value'] != expected_value:
                raise AssertionError(f"GSTR output mismatch in {filename}:{original_row['key']}")
        path.write_bytes(output)
        print(filename, 'updated rows', len(changed))
    report = WORK / 'ui_layout_repairs.json'
    report.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report)
if __name__ == '__main__':
    main()
