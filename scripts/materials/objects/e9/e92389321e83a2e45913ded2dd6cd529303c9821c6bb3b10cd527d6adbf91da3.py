"""Versioned full manual overlay with the approved spacing-only IPS update."""
import _ptp_source_config_b55e1740dd as _ptp_config
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import sys
import zipfile
WORK = Path(__file__).resolve().parent
OUT = WORK / 'spacing0_v031_20261205'
sys.path.insert(0, str(WORK))
from package_revision import make_ips
VERSION = '0.3.1'
TID = '01002AB02254C000'
OUTPUT = Path(_ptp_config.value('input_23854ebd76'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(root, name):
    return json.loads((root / name).read_text(encoding='utf-8'))

def main():
    change = load(OUT, 'spacing_change_manifest.json')
    layout = load(OUT, 'native_layout_verification.json')
    assert layout['status'] == 'PASS' and layout['failures'] == 0
    assert layout['short_final_rows'] == 0
    image = (OUT / 'main.spacing0.flat').read_bytes()
    assert sha(image) == change['candidate_image_sha256'] == layout['candidate_image_sha256']
    for name, expected in change['frozen_inputs'].items():
        assert sha((WORK / name).read_bytes()) == expected
    old_record = load(WORK, 'release_record.json')
    old_archive = Path(old_record['archive'])
    assert sha(old_archive.read_bytes()) == change['baseline_archive_sha256']
    original = (WORK / 'main.flat').read_bytes()
    assert sha(original) == change['source_image_sha256']
    ips, records = make_ips(original, image)
    (OUT / 'revision.ips').write_bytes(ips)
    target = OUTPUT / f'Glass Heart Princess for Nintendo Switch_v{VERSION}_简体中文补丁_20261205.zip'
    assert not target.exists(), target
    summary = deepcopy(old_record['summary'])
    summary['inherited_ui_native_metrics_v030'] = summary.pop('ui_native_metrics')
    summary.update(patch_version=VERSION, date='2026-12-05', patched_flat_sha256=sha(image), ips_sha256=sha(ips), ips_records=records, native_layout=layout, spacing_revision=change, predecessor_archive_sha256=old_record['sha256'], unchanged_unmarked_table_render_cases=779, original_page_layout_retained=True, resource_validation='All 3 CPK byte streams are identical to independently verified v0.3.0; frozen wording, line controls, tables and fonts retained', runtime_tested=False)
    build = summary['build_id']
    exefs = f'atmosphere/exefs_patches/GHP_zh_031/{build}.ips'
    readme = f"Glass Heart Princess for Nintendo Switch 简体中文补丁 v{VERSION}\n制作日期：2026年12月5日\n\n适用：Nintendo Switch；Title ID：{TID}\n原版 Application CNMT version 0（v1.0.0）。\nBuild ID：{build}{_ptp_config.value('text_data_1f303a2a95')}{TID}{_ptp_config.value('text_data_c4dbf2b17e')}"
    with zipfile.ZipFile(old_archive) as old:
        runtime = {name: old.read(name) for name in old.namelist() if name.startswith('atmosphere/') and name.endswith('.CPK')}
        assert len(runtime) == 3
        for name, data in runtime.items():
            expected = summary['cpk'][Path(name).name]['output_sha256']
            assert sha(data) == expected
        docs = {name: old.read(name) for name in old.namelist() if not name.startswith('atmosphere/') and name not in ('安装说明.txt', '校验报告.json', 'SHA256SUMS.txt')}
    runtime[exefs] = ips
    docs['安装说明.txt'] = readme.encode('utf-8-sig')
    docs['校验报告.json'] = json.dumps(summary, ensure_ascii=False, indent=2).encode('utf-8')
    docs['字距修订记录.json'] = json.dumps(change, ensure_ascii=False, indent=2).encode('utf-8')
    docs['预览/字距6与0对比.png'] = (WORK / 'body_spacing_preview_20261205/正文十字_字距6与0对比.png').read_bytes()
    hashes = {name: sha(data) for name, data in runtime.items()}
    docs['SHA256SUMS.txt'] = ''.join((value + '  ' + name + '\n' for name, value in sorted(hashes.items()))).encode('utf-8')
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in {**runtime, **docs}.items():
            z.writestr(name, data)
    record = {'archive': str(target), 'sha256': sha(target.read_bytes()), 'bytes': target.stat().st_size, 'summary': summary, 'runtime_hashes': hashes, 'predecessor_sha256': old_record['sha256']}
    (OUT / 'release_record.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'archive': str(target), 'bytes': record['bytes'], 'sha256': record['sha256']}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
