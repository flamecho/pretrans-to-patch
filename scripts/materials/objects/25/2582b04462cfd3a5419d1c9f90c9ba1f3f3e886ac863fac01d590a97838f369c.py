from __future__ import annotations
import _ptp_source_config_71baaf8fed as _ptp_config
import hashlib
import json
import math
import os
import shutil
from pathlib import Path
from test_preserve_iso_record_lengths import BLOCK, Iso9660, compare_equal_span, count_differences, sha256_file
ROOT = Path(_ptp_config.value('input_9f52294989'))
MATRIX = ROOT / 'startup_matrix_20261202'
SOURCE_ORIGINAL = Path(_ptp_config.value('input_b98a0e7bde'))
SOURCE_A = MATRIX / 'A_original_eboot_translated_resources.iso'
OUTPUT = MATRIX / 'H_only_restore_original_resource_tails.iso'
REPORT = OUTPUT.with_suffix('.json')
TARGETS = {'/PSP_GAME/USRDIR/MES.DAT': {'patch_path': ROOT / 'build_eboot_ready' / 'MES.DAT', 'original_length': 3598336, 'patch_sha256': '8bbb710cf2eea27c8c36e8443a9113e3b969bb0b4d76d77d0fc0779380a674a1'}, '/PSP_GAME/USRDIR/RES.DAT': {'patch_path': ROOT / 'build_eboot_ready' / 'RES.DAT', 'original_length': 2681796, 'patch_sha256': '38422326b4105f294d1a419fad0174123c2031fb8c4de4cf294a1584fda57322'}}

def raw_region(iso: Iso9660, start: int, length: int) -> bytes:
    iso.stream.seek(start)
    result = iso.stream.read(length)
    if len(result) != length:
        raise ValueError('ISO 原始资源尾部读取不完整。')
    return result

def main() -> None:
    for path in (SOURCE_ORIGINAL, SOURCE_A):
        if not path.is_file():
            raise FileNotFoundError(path)
    if OUTPUT.exists() or REPORT.exists():
        raise FileExistsError('H 对照 ISO 或报告已存在，拒绝覆盖。')
    for path, target in TARGETS.items():
        actual = sha256_file(target['patch_path'])
        if actual != target['patch_sha256']:
            raise ValueError(f'汉化资源哈希不匹配：{path}: {actual}')
    original_iso = Iso9660(SOURCE_ORIGINAL)
    a_iso = Iso9660(SOURCE_A)
    try:
        spans = {}
        for path, target in TARGETS.items():
            original_record = original_iso.member_info(path)
            a_record = a_iso.member_info(path)
            patch_length = target['patch_path'].stat().st_size
            if original_record['lba'] != a_record['lba']:
                raise ValueError(f'ISO LBA 不一致：{path}')
            if original_record['length'] != target['original_length']:
                raise ValueError(f'原版文件长度不匹配：{path}')
            if a_record['length'] != patch_length:
                raise ValueError(f'A 版文件长度不符合预期：{path}')
            allocated_length = math.ceil(target['original_length'] / BLOCK) * BLOCK
            start = original_record['lba'] * BLOCK + patch_length
            end = original_record['lba'] * BLOCK + allocated_length
            original_tail = raw_region(original_iso, start, end - start)
            a_tail = raw_region(a_iso, start, end - start)
            spans[path] = {'lba': original_record['lba'], 'record_length_kept_from_a': a_record['length'], 'original_record_length': original_record['length'], 'patch_length': patch_length, 'allocated_capacity': allocated_length, 'tail_start': start, 'tail_end': end, 'tail_length': len(original_tail), 'tail_sha256': hashlib.sha256(original_tail).hexdigest(), 'a_tail_sha256': hashlib.sha256(a_tail).hexdigest(), 'original_tail': original_tail}
    finally:
        original_iso.close()
        a_iso.close()
    shutil.copyfile(SOURCE_A, OUTPUT)
    with OUTPUT.open('r+b') as output_stream:
        for path, span in spans.items():
            output_stream.seek(span['tail_start'])
            output_stream.write(span.pop('original_tail'))
        output_stream.flush()
        os.fsync(output_stream.fileno())
    check = Iso9660(OUTPUT)
    try:
        for path, span in spans.items():
            record = check.member_info(path)
            if record['lba'] != span['lba']:
                raise AssertionError(f'H 版资源 LBA 改变：{path}')
            if record['length'] != span['record_length_kept_from_a']:
                raise AssertionError(f'H 版 ISO 文件长度记录改变：{path}')
            payload_hash = check.hash_member(path)
            if payload_hash != TARGETS[path]['patch_sha256']:
                raise AssertionError(f'H 版汉化资源前缀改变：{path}')
            tail = raw_region(check, span['tail_start'], span['tail_length'])
            if hashlib.sha256(tail).hexdigest() != span['tail_sha256']:
                raise AssertionError(f'H 版原始资源尾部回读失败：{path}')
    finally:
        check.close()
    allowed_spans = sorted(((span['tail_start'], span['tail_end'], path) for path, span in spans.items()))
    for previous, current in zip(allowed_spans, allowed_spans[1:]):
        if previous[1] > current[0]:
            raise ValueError(f'ISO 资源尾部区域重叠：{previous[2]} / {current[2]}')
    changed_counts = {}
    with SOURCE_A.open('rb') as left, OUTPUT.open('rb') as right:
        position = 0
        for start, end, path in allowed_spans:
            compare_equal_span(left, right, position, start - position)
            changed_counts[path] = count_differences(left, right, start, end - start)
            position = end
        compare_equal_span(left, right, position, SOURCE_A.stat().st_size - position)
    report_spans = {path: {key: value for key, value in span.items() if key != 'original_tail'} for path, span in spans.items()}
    report = {'purpose': '与 A 版对照：保留 A 的 ISO 目录长度记录和汉化资源前缀，只恢复原版 MES/RES 文件末尾到原容量的字节。', 'source_a_iso': str(SOURCE_A), 'source_a_iso_sha256': sha256_file(SOURCE_A), 'original_iso': str(SOURCE_ORIGINAL), 'output_iso': str(OUTPUT), 'output_iso_size': OUTPUT.stat().st_size, 'output_iso_sha256': sha256_file(OUTPUT), 'restored_resource_tails': report_spans, 'changed_bytes_in_tail_regions': changed_counts, 'outside_resource_tail_regions_identical_to_a': True, 'runtime_tested': False}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
