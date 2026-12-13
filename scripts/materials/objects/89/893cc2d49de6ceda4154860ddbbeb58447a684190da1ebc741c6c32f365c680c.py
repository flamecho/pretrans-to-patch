"""Independent, nonmutating PCSG00580 SELF/UI byte verification.

Can verify a byte string taken directly out of the final patch ZIP. No import
from the native EBOOT writer is made, and no executable is launched.
"""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
ROOT = Path(__file__).resolve().parent
SOURCE_ELF_SHA256 = '1a042f545caf4bb34925d16a8c99758d788b647c476ad0ae422634b86470298f'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_native_eboot(payload):
    original = (ROOT / 'analysis/eboot.original.elf').read_bytes()
    source_self = (ROOT / 'source/eboot.bin').read_bytes()
    expected = json.loads((ROOT / 'analysis/native-eboot-build-report.json').read_text(encoding='utf-8'))
    mappings_blob = (ROOT / 'native_ui_translations.json').read_bytes()
    mappings = json.loads(mappings_blob.decode('utf-8'))
    assert sha(original) == SOURCE_ELF_SHA256
    assert sha(mappings_blob) == expected['translation_mapping_sha256']
    assert payload[:4] == b'SCE\x00' and payload[:4] != b'\x7fELF'
    assert struct.unpack_from('<H', payload, 8)[0] == 192
    assert sha(payload) == expected['output_sha256']
    assert len(payload) == expected['output_bytes']
    scripts = Path(_ptp_config.value('input_2f5ba46c0f'))
    sys.path.insert(0, str(scripts))
    from read_vita_fself import decode_fself
    elf, container = decode_fself(payload)
    assert len(elf) == len(original)
    assert sha(elf) == expected['patched_elf_sha256']
    reconstructed = bytearray(original)
    allowed = bytearray(len(original))
    records = expected['declared_text_spans']
    assert len(records) == 25
    seen_addresses = set()
    for record in records:
        address, position = (record['va'], record['elf_offset'])
        assert address == 2164260864 + position - 224
        assert address not in seen_addresses
        seen_addresses.add(address)
        source, target = (record['source'], mappings[record['source']])
        assert record['target'] == target
        raw_source, raw_target = (source.encode('utf-8'), target.encode('utf-8'))
        size = len(raw_source) + 1
        assert size == record['span_length_including_nul']
        assert original[position - 1] == 0
        assert original[position:position + size] == raw_source + b'\x00'
        assert len(raw_target) < size
        assert not any(allowed[position:position + size])
        allowed[position:position + size] = b'\x01' * size
        replacement = raw_target + bytes(size - len(raw_target))
        assert elf[position:position + size] == replacement
        reconstructed[position:position + size] = replacement
        assert source.count('\n') == target.count('\n')
        assert re.findall('%[^a-zA-Z%]*[a-zA-Z%]', source) == re.findall('%[^a-zA-Z%]*[a-zA-Z%]', target)
        assert record['references']
        assert all((ref['target_va'] == address for ref in record['references']))
        assert not record['interior_references']
    assert bytes(reconstructed) == elf
    assert all((a == b or allowed[p] for p, (a, b) in enumerate(zip(original, elf))))
    assert elf[:224] == original[:224]
    phoff = struct.unpack_from('<I', original, 28)[0]
    phentsize, phnum = struct.unpack_from('<HH', original, 42)
    assert elf[phoff:phoff + phentsize * phnum] == original[phoff:phoff + phentsize * phnum]
    for number in range(phnum):
        typ, start, _, _, size, *_ = struct.unpack_from('<8I', original, phoff + number * phentsize)
        if typ != 1:
            assert elf[start:start + size] == original[start:start + size]
    assert payload[128:160] == source_self[128:160]
    assert expected['runtime_tested'] is False and expected['bootability_verified'] is False
    return {'verified': True, 'format': 'C0 clear/compressed SELF', 'text_objects': len(records), 'container_sha256': sha(payload), 'elf_sha256': sha(elf), 'non_text_bytes_and_relocations_unchanged': True, 'exact_frozen_translation_objects': True, 'runtime_tested': False, 'bootability_verified': False}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('eboot', nargs='?', type=Path, default=ROOT / 'build/eboot.bin')
    parser.add_argument('--report', type=Path, default=ROOT / 'analysis/native-eboot-independent-verification.json')
    args = parser.parse_args()
    report = verify_native_eboot(args.eboot.read_bytes())
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
