from __future__ import annotations
import _ptp_source_config_0ffdd27a63 as _ptp_config
import hashlib
import json
import sys
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_punctuation_first as a
from finalize_wraps import LEDGER
b = a.b
OUTPUT = b.OUTPUT / '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.5_霞鹜晰黑_内嵌标点与语义换行修正_20261204.zip'
TEMP = b.WORK / 'build_v5' / (OUTPUT.stem + '.staging.zip')
BUILD_REPORT = b.WORK / 'build_v5/build_report.json'
SUMS = 'SHA256SUMS.txt'

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def label_targets(records, labels):
    mapping = {r['relative']: i for i, r in enumerate(records)}
    return {key: mapping[value] for key, value in labels.items()}

def controls(record):
    return {key: value for key, value in record.items() if key not in {'text', 'offset', 'relative', 'end', 'new_relative'}}

def main():
    if OUTPUT.exists() or TEMP.exists():
        raise FileExistsError(OUTPUT if OUTPUT.exists() else TEMP)
    assert b.sha(a.BASE) == a.EXPECTED_SHA
    ledger = json.loads(LEDGER.read_text(encoding='utf-8'))
    assert ledger['baseline_sha256'] == a.EXPECTED_SHA
    changes = {(row['file'], row['ordinal']): row for row in ledger['changes']}
    assert len(changes) == ledger['changed_records']
    font_cache = b.WORK / 'build_v5/fonts'
    font_report = json.loads((font_cache / 'font_bundle_audit.json').read_text(encoding='utf-8'))
    assert font_report['baseline_sha256'] == a.EXPECTED_SHA
    bundle_rows = {row['bundle']: row for row in font_report['bundles']}
    assert len(bundle_rows) == 10 and font_report['embedded_font_objects'] == 40
    changed_members = []
    csr_reports = {}
    hashes = {}
    with zipfile.ZipFile(a.BASE) as baseline:
        names = baseline.namelist()
        assert len(names) == len(set(names))
        with zipfile.ZipFile(TEMP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            for info in baseline.infolist():
                name = info.filename
                if name == SUMS:
                    continue
                old = baseline.read(name)
                new = old
                if name in bundle_rows:
                    expected = bundle_rows[name]
                    assert digest(old) == expected['baseline_sha256']
                    new = (font_cache / name.rsplit('/', 1)[-1]).read_bytes()
                    assert digest(new) == expected['release_sha256']
                elif name.startswith(b.CSR_PREFIX) and name.endswith('.CSR'):
                    filename = name.rsplit('/', 1)[-1]
                    records, labels = b.parse_csr(old)
                    original_targets = label_targets(records, labels)
                    here = []
                    for ordinal, record in enumerate(records):
                        proposal = changes.get((filename, ordinal))
                        if proposal is None:
                            continue
                        assert record['text'] == proposal['before'], (filename, ordinal)
                        assert record['op'] in ([6, 1], [6, 3]), (filename, ordinal, record['op'])
                        assert b.clean_text(record['text']) == b.clean_text(proposal['after'])
                        record['text'] = proposal['after']
                        here.append(ordinal)
                    if here:
                        new = b.serialize_csr(old, records, labels)
                        readback, rb_labels = b.parse_csr(new)
                        b.verify_flow(readback)
                        assert len(readback) == len(records)
                        assert label_targets(readback, rb_labels) == original_targets
                        for left, right in zip(records, readback):
                            assert controls(left) == controls(right)
                            if 'text' in left:
                                assert left['text'] == right['text']
                        csr_reports[filename] = {'changed_records': len(here), 'ordinals': here}
                elif name.startswith('README_'):
                    original = old.decode('utf-8').split('版本记录：', 1)[0].rstrip()
                    original = original.replace(_ptp_config.value('original_text_bbc5d74550'), _ptp_config.value('replacement_text_3b44f83448'))
                    new = (original + '\n\n' + f"本次修订（v1.5，2026-12-04）：\n- 相对v1.4修正{len(changes):,}{_ptp_config.value('text_data_1c714af59f')}").encode('utf-8')
                elif name == 'FONT_MODIFICATIONS.txt':
                    new = old + _ptp_config.value('text_data_008d8d09db').encode('utf-8')
                if new != old:
                    changed_members.append(name)
                hashes[name] = digest(new)
                target.writestr(info, new)
            assert sum((row['changed_records'] for row in csr_reports.values())) == len(changes)
            manifest = ''.join((f'{hashes[name]}  {name}\n' for name in names if name != SUMS))
            target.writestr(SUMS, manifest.encode('utf-8'))
    assert set(changed_members) == {*(b.CSR_PREFIX + name for name in csr_reports), *bundle_rows, 'README_安装与说明.txt', 'FONT_MODIFICATIONS.txt'}
    report = {'baseline': str(a.BASE), 'baseline_sha256': a.EXPECTED_SHA, 'staging_zip': str(TEMP), 'release': str(OUTPUT), 'staging_sha256': b.sha(TEMP), 'archive_member_count': len(names), 'changed_members': changed_members + [SUMS], 'csr_files': csr_reports, 'changed_records': len(changes), 'font_bundles': len(bundle_rows), 'embedded_font_objects': font_report['embedded_font_objects'], 'ledger': str(LEDGER), 'runtime_tested': False}
    b.save(BUILD_REPORT, report)
    b.log(f'v1.5待验收补丁已构建：{len(changes)}条软换行修订、10份prefab内40个字体，外置字体保持已批准字节。旧版ZIP保留；正在从新ZIP独立回读并验证全部载荷，验收通过后发布。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
