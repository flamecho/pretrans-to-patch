"""Adapt the accepted mirrored-SELF builder to FD's independently locked source."""
import _ptp_source_config_c2377310ae as _ptp_config
import importlib.util
import re
import struct
from fd_common import ROOT, OLD, MAIN, DURABLE, load, save, sha, log

def main():
    folder = ROOT / 'native_ui'
    gate = load(folder / 'independent_verification_build.json')
    assert gate['status'] == 'PASS_INDEPENDENT_FD_UI_AOT_AND_RELOCATION_READBACK'
    elf = folder / 'MonoAssembliesPSP2.elf'
    assert sha(elf) == gate['elf_sha256']
    source_elf = ROOT / 'native_source/MonoAssembliesPSP2.elf'
    source_self = OLD / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'
    before, target, container = (source_elf.read_bytes(), elf.read_bytes(), source_self.read_bytes())
    phdr = [struct.unpack_from('<8I', before, 52 + i * 32) for i in range(5)]
    descriptors_at = struct.unpack_from('<Q', container, 88)[0]
    descriptors = [struct.unpack_from('<QQIIII', container, descriptors_at + i * 32) for i in range(5)]
    allowed = []
    for a, b in sorted(load(folder / 'allowed_elf_ranges.json')):
        if allowed and a <= allowed[-1][1]:
            allowed[-1] = (allowed[-1][0], max(allowed[-1][1], b))
        else:
            allowed.append((a, b))
    redirects = load(folder / 'redirected_literals.json')
    reloc_allowed = {(row['relocation_record_file_offset'] + 4, row['relocation_record_file_offset'] + 8) for row in redirects}
    loads = [(h[1], h[1] + h[4]) for h in phdr if h[0] == 1]
    for a, b in allowed:
        assert any((x <= a < b <= y for x, y in loads)) or any((x <= a < b <= y for x, y in reloc_allowed))
    for a, b in reloc_allowed:
        p = a - 4
        bits, addend, relative = struct.unpack_from('<III', target, p)
        assert bits == 528 and target[p:p + 4] == before[p:p + 4] and (target[p + 8:p + 12] == before[p + 8:p + 12])
        assert u32(target, phdr[0][1] + relative) == phdr[1][2] + addend
    origin = MAIN / 'revision_ui_outline_20261205/build_module_with_gated_abs32.py'
    text = origin.read_text('utf-8')
    text = text.replace("SOURCE_SELF = WORK / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'", "SOURCE_SELF = WORK / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'")
    text = text.replace("SOURCE_ELF = WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf'", "SOURCE_ELF = Path(__file__).resolve().parent / 'native_source/MonoAssembliesPSP2.elf'")
    text = text.replace('014aed4f5a89c60b62f0118c85d5938326ff6a09adf645000d6d0019ee15b6d3', sha(source_self))
    text = text.replace('6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715', sha(source_elf))
    source_contract = struct.unpack_from('<3Q', container, 16)
    text = text.replace('== 35212728', f'== {len(before)}')
    text = text.replace('(4096, 35212728, 9463102)', repr(source_contract))
    text, n = re.subn('EXPECTED_PROGRAM_HEADERS = \\[.*?\\n\\]', 'EXPECTED_PROGRAM_HEADERS = ' + repr(phdr), text, count=1, flags=re.S)
    assert n == 1
    text, n = re.subn('EXPECTED_SELF_DESCRIPTORS = \\[.*?\\n\\]', 'EXPECTED_SELF_DESCRIPTORS = ' + repr(descriptors), text, count=1, flags=re.S)
    assert n == 1
    text = text.replace('Version-locked C0 clear/compressed SELF builder for TYB MAIN', 'Version-locked C0 clear/compressed SELF builder for TYB FAN DISC')
    builder_path = ROOT / 'fd_source_locked_self_builder.py'
    assert not builder_path.exists()
    builder_path.write_text(text, encoding='utf-8')
    spec = importlib.util.spec_from_file_location('fd_locked_self_builder', builder_path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    out = folder / 'Media/Modules/MonoAssembliesPSP2.suprx'
    out.parent.mkdir()
    builder.build(elf, out, out.with_suffix('.suprx.json'), allowed)
    detailed = load(out.with_suffix('.suprx.json'))
    result = {'status': 'PASS_FD_SELF_ALL_SEGMENTS_AND_MIRRORED_VIEWS', 'module': str(out), 'sha256': sha(out), 'bytes': out.stat().st_size, 'decoded_elf_sha256': gate['elf_sha256'], 'source_self_sha256': sha(source_self), 'source_elf_sha256': sha(source_elf), 'source_locked_builder': str(builder_path), 'source_locked_builder_sha256': sha(builder_path), 'all_5_segment_payloads_exact': True, 'both_embedded_and_mirrored_elf_views_verified': True, 'program_headers_virtual_addresses_sizes_unchanged': True, 'abs32_addend_changes_outside_load_segments_exactly_gated': len(reloc_allowed), 'runtime_tested': False, 'bootability_verified': False, 'requires_compatible_unsigned_environment': True, 'original_retail_authentication_claimed': False}
    save(folder / 'module_verification.json', result)
    save(DURABLE / 'FD原生模块_SELF双视图核验.json', result)
    log(_ptp_config.value('text_data_b5b68efbce'))
    print(result)

def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]
if __name__ == '__main__':
    main()
