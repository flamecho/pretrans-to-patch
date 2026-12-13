"""Package the verified fixed-layout UI module with exact ABS32 addend gates.

The prior source-locked SELF builder is reused in a local reviewable fork. Its
PT_LOAD-only range gate is extended solely for the 71 independently validated
main-table ABS32 addend fields; no header, new segment or loader is introduced.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
from project import WORK, DURABLE, log, save, sha

def main():
    root = WORK / 'revision_ui_outline_20261205'
    candidate = root / 'complete_native_ui_v3'
    gate = json.loads((candidate / 'independent_ui_verification.json').read_text('utf-8'))
    assert gate['status'] == 'PASS_INDEPENDENT_COMPLETE_UI_NATIVE_AND_RELOCATION_READBACK'
    elf = candidate / 'MonoAssembliesPSP2.elf'
    assert sha(elf) == gate['elf_sha256']
    original = (WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf').read_bytes()
    target = elf.read_bytes()
    headers = [struct.unpack_from('<8I', original, 52 + 32 * i) for i in range(5)]
    allowed = json.loads((candidate / 'allowed_elf_ranges.json').read_text('utf-8'))
    merged = []
    for a, b in sorted(allowed):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    redirects = json.loads((candidate / 'redirected_display_fields.json').read_text('utf-8'))
    relranges = {(r['relocation_record_file_offset'] + 4, r['relocation_record_file_offset'] + 8) for r in redirects}
    loads = [(p[1], p[1] + p[4]) for p in headers if p[0] == 1]
    for a, b in merged:
        if any((x <= a < b <= y for x, y in loads)):
            continue
        assert any((x <= a < b <= y for x, y in relranges)), (hex(a), hex(b))
    for a, b in relranges:
        pos = a - 4
        bits, addend, offset = struct.unpack_from('<III', target, pos)
        assert bits == 528 and target[pos:pos + 4] == original[pos:pos + 4]
        assert target[pos + 8:pos + 12] == original[pos + 8:pos + 12]
        assert headers[2][1] <= pos and pos + 12 <= headers[2][1] + headers[2][4]
        literal = headers[0][1] + offset
        assert struct.unpack_from('<I', target, literal)[0] == headers[1][2] + addend
    source = WORK / 'diagnostic_resource_audit_20261205/build_yamanote_module_fself.py'
    text = source.read_text('utf-8')
    before = 'loads = [(ph[1], ph[1] + ph[4]) for ph in headers if ph[0] == 1]'
    after = 'loads = [(ph[1], ph[1] + ph[4]) for ph in headers if ph[0] == 1 or (ph[0] == 0x60000000 and ph[6] == 0)]'
    assert text.count(before) == 1
    text = text.replace(before, after)
    entry = "if __name__ == '__main__':\n    main()"
    assert text.count(entry) == 1
    text = text.replace(entry, "if __name__ == '__main__':\n    raise SystemExit('Use package_complete_native_module_20261205.py for the exact typed ABS32 gates.')")
    text = '# Local fixed-layout fork: only independently gated ABS32 addends may change outside PT_LOAD.\n' + text
    fork = root / 'build_module_with_gated_abs32.py'
    assert not fork.exists()
    fork.write_text(text, encoding='utf-8')
    spec = importlib.util.spec_from_file_location('gated_ui_self_builder', fork)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = candidate / 'Media/Modules/MonoAssembliesPSP2.suprx'
    output.parent.mkdir()
    report_path = output.with_suffix('.suprx.json')
    module.build(elf, output, report_path, merged)
    report = json.loads(report_path.read_text('utf-8'))
    result = {'status': 'PASS_COMPLETE_UI_SELF_DUAL_VIEW_READBACK', 'module': str(output), 'sha256': sha(output), 'bytes': output.stat().st_size, 'decoded_elf_sha256': report['input_elf_sha256'], 'source_builder': str(source), 'source_builder_sha256': sha(source), 'local_gated_fork': str(fork), 'fork_sha256': sha(fork), 'strict_source_self_and_elf_hash_locks_retained': True, 'program_headers_offsets_virtual_addresses_and_segment_count_unchanged': True, 'exact_changed_abs32_addend_fields': len(relranges), 'all_5_segments_roundtrip_exact': True, 'embedded_and_mirror_loader_views_checked': True, 'runtime_tested': False, 'bootability_verified': False, 'source_assembly_metadata_type_method_tables_and_guid_preserved': True, 'new_native_routines_or_external_helpers_added': False, 'authentication': 'C0 clear/compressed container for compatible unsigned environments; original retail authentication is not claimed.'}
    save(candidate / 'module_package_verification.json', result)
    save(DURABLE / '辞典与描边修订_20261205/原生模块双视图封装核验.json', result)
    log(f'完整UI原生模块已封装并双读者回读：五段解码等于已独立核验ELF，镜像头/加载视图边界通过；仅同步文字引用与初始化数据及{len(relranges)}个精确ABS32附加数，原程序段布局保持、无新增原生例程，尚未安装/运行。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
