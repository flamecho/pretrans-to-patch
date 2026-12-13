"""Version-locked C0 clear/compressed SELF builder for TYB FAN DISC's AOT module.

Builds analysis candidates only. Does not install, sign, launch, or establish
bootability. Input changes must be fixed-size, declared and inside PT_LOADs.
"""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib
WORK = Path(__file__).resolve().parent.parent
SOURCE_SELF = WORK / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'
SOURCE_ELF = Path(__file__).resolve().parent / 'native_source/MonoAssembliesPSP2.elf'
SELF_SHA256 = '00c80c3b645c21357703a6eb26b4c34c366bc901fcbf95db052816a23b68d60d'
ELF_SHA256 = '1dfa4884f6ec136ad3e4d5d3a57ac9acbbb4e1b00a6bfc99bb07ff8c7524cb3e'
SKILL_SCRIPTS = Path(_ptp_config.value('input_3b8d8dff62'))
sys.path.insert(0, str(SKILL_SCRIPTS))
from read_vita_fself import decode_fself
from verify_vita_fself_dump_view import audit as audit_dump_view
MAX_BYTES = 64 * 1024 * 1024
EXPECTED_PROGRAM_HEADERS = [(1, 224, 2164260864, 0, 26099584, 26099584, 5, 16), (1, 26099808, 2190360576, 0, 3504056, 3856064, 6, 16), (1610612736, 29604000, 0, 0, 3015408, 0, 0, 16), (1610612736, 32619408, 0, 0, 81176, 0, 65536, 16), (1879047937, 29603872, 0, 0, 126, 0, 0, 16)]
EXPECTED_SELF_DESCRIPTORS = [(4320, 6787302, 2, 0, 1, 0), (6791632, 872959, 2, 0, 1, 0), (7664656, 891719, 2, 0, 1, 0), (8556384, 29343, 2, 0, 1, 0), (7664608, 41, 2, 0, 1, 0)]

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def bounded_read(path):
    require(path.is_file() and 128 <= path.stat().st_size <= MAX_BYTES, f'Unsupported file/magnitude: {path}')
    return path.read_bytes()

def unpack(data, fmt, offset):
    require(0 <= offset <= len(data) - struct.calcsize(fmt), f'Read outside input at {offset:#x}')
    return struct.unpack_from(fmt, data, offset)

def align(value, boundary):
    return value + boundary - 1 & ~(boundary - 1)

def parse_range(text):
    try:
        start, length = (int(v, 0) for v in text.split(':'))
    except (ValueError, TypeError) as error:
        raise argparse.ArgumentTypeError('Use START:LENGTH, e.g. 0x1234:0x20') from error
    if start < 0 or length <= 0 or start + length > MAX_BYTES:
        raise argparse.ArgumentTypeError('Invalid allowed change range')
    return (start, start + length)

def actual_differences(original, target):
    spans = []
    start = None
    for offset, (a, b) in enumerate(zip(original, target)):
        if a != b and start is None:
            start = offset
        elif a == b and start is not None:
            spans.append((start, offset))
            start = None
    if start is not None:
        spans.append((start, len(original)))
    return spans

def build(elf_path, output, report_path, allowed):
    require(not output.exists() and (not report_path.exists()), 'Refusing to overwrite an existing candidate or report')
    require(output.parent.is_dir() and report_path.parent.is_dir(), 'Output/report parent directory must already exist')
    original_self = bounded_read(SOURCE_SELF)
    original_elf = bounded_read(SOURCE_ELF)
    target = bounded_read(elf_path)
    require(sha(original_self) == SELF_SHA256, 'Unsupported source SELF hash')
    require(sha(original_elf) == ELF_SHA256, 'Unsupported baseline ELF hash')
    require(len(target) == len(original_elf) == 32700584, 'Only fixed-size ELF changes are supported')
    require(original_self[:4] == b'SCE\x00', 'Missing SCE header')
    require(unpack(original_self, '<IHHI', 4) == (3, 1344, 1, 1536), 'Unexpected source SCE version/auth/type/metadata layout')
    header_length, elf_size, old_self_size = unpack(original_self, '<3Q', 16)
    require((header_length, elf_size, old_self_size) == (4096, 32700584, 8585727), 'Unsupported source size/header contract')
    elf_at, ph_at = unpack(original_self, '<2Q', 64)
    segment_at = unpack(original_self, '<Q', 88)[0]
    require((elf_at, ph_at, segment_at) == (160, 224, 384), 'Unexpected embedded header/program/segment descriptor positions')
    require(target[:7] == b'\x7fELF\x01\x01\x01' and unpack(target, '<H', 18)[0] == 40, 'Only little-endian ELF32 ARM is supported')
    phoff = unpack(target, '<I', 28)[0]
    ehsize, phsize, phnum, shsize, shnum, shstr = unpack(target, '<6H', 40)
    require((phoff, ehsize, phsize, phnum) == (52, 52, 32, 5), 'Unexpected ELF program table')
    require(unpack(target, '<I', 32)[0] == 0 and shnum == 0, 'Section-header-bearing ELF unsupported')
    prefix_size = phoff + phnum * phsize
    require(target[:prefix_size] == original_elf[:prefix_size], 'ELF header or program table was changed')
    require(original_self[elf_at:elf_at + 52] == target[:52], 'Embedded ELF header mismatch')
    headers = [unpack(target, '<8I', phoff + i * 32) for i in range(phnum)]
    descriptors = [unpack(original_self, '<QQIIII', segment_at + i * 32) for i in range(phnum)]
    require(headers == EXPECTED_PROGRAM_HEADERS and descriptors == EXPECTED_SELF_DESCRIPTORS, 'Unsupported source program or descriptor table')
    for index, ph in enumerate(headers):
        require(original_self[ph_at + index * 32:ph_at + (index + 1) * 32] == original_elf[phoff + index * 32:phoff + (index + 1) * 32], f'Original embedded program descriptor mismatch {index}')
        require(ph[1] <= len(target) and ph[4] <= len(target) - ph[1], f'ELF payload {index} outside input')
    allowed = sorted(allowed)
    require(all((a[1] <= b[0] for a, b in zip(allowed, allowed[1:]))), 'Allowed ranges overlap')
    loads = [(ph[1], ph[1] + ph[4]) for ph in headers if ph[0] == 1 or (ph[0] == 1610612736 and ph[6] == 0)]
    for start, end in allowed:
        require(any((left <= start < end <= right for left, right in loads)), f'Allowed change range {start:#x}:{end - start:#x} is not contained in a PT_LOAD')
    differences = actual_differences(original_elf, target)
    for start, end in differences:
        require(any((left <= start < end <= right for left, right in allowed)), f'Undeclared ELF difference at {start:#x}:{end - start:#x}')
    metadata_relative = unpack(original_self, '<I', 12)[0]
    metadata_absolute = 48 + metadata_relative
    require(metadata_absolute == 1584 and 128 <= metadata_absolute <= header_length, 'Invalid metadata relative-to-SCE-header interpretation')
    first_elf_payload = min((ph[1] for ph in headers if ph[4]))
    require(first_elf_payload == 224 and prefix_size <= first_elf_payload, 'ELF prefix overlaps a payload')
    first_packed = header_length + first_elf_payload
    require(first_packed == min((d[0] for d in descriptors)), 'Unsupported mirrored-prefix space')
    compressed = [zlib.compress(target[ph[1]:ph[1] + ph[4]], 9) for ph in headers]
    placement_order = sorted(range(phnum), key=lambda i: descriptors[i][0])
    cursor = first_packed
    placements = {}
    for index in placement_order:
        placements[index] = cursor
        cursor = align(cursor + len(compressed[index]), 16)
    declared_self_size = cursor
    output_length = align(declared_self_size, 512)
    require(output_length <= MAX_BYTES, 'Oversized output')
    candidate = bytearray(output_length)
    candidate[:first_packed] = original_self[:first_packed]
    struct.pack_into('<H', candidate, 8, 192)
    struct.pack_into('<Q', candidate, 32, declared_self_size)
    candidate[metadata_absolute:header_length] = b'\x00' * (header_length - metadata_absolute)
    candidate[elf_at:elf_at + 52] = target[:52]
    candidate[ph_at:ph_at + phnum * 32] = target[phoff:prefix_size]
    candidate[header_length:first_packed] = target[:first_elf_payload]
    rows = []
    for index, (ph, packed) in enumerate(zip(headers, compressed)):
        position = placements[index]
        require(first_packed <= position <= len(candidate) - len(packed), f'Packed payload {index} outside output')
        candidate[position:position + len(packed)] = packed
        struct.pack_into('<QQIIII', candidate, segment_at + index * 32, position, len(packed), 2, 0, 2, 0)
        rows.append({'index': index, 'program_type': hex(ph[0]), 'elf_offset': ph[1], 'elf_size': ph[4], 'original_packed_offset': descriptors[index][0], 'packed_offset': position, 'packed_size': len(packed), 'plain_sha256': sha(target[ph[1]:ph[1] + ph[4]])})
    control_at, control_size = unpack(original_self, '<2Q', 104)
    require((control_at, control_size) == (560, 704), 'Unsupported control extent')
    control_end = control_at + control_size
    require(control_end <= metadata_absolute, 'Control information overlaps metadata')
    position = control_at
    digests_updated = 0
    while position < control_end:
        kind, size, more = unpack(original_self, '<IIQ', position)
        require(16 <= size <= control_end - position, 'Invalid control record extent')
        if kind == 4:
            require(size == 80 and original_self[position + 36:position + 68] == hashlib.sha256(original_elf).digest(), 'Source ELF control digest mismatch')
            candidate[position + 36:position + 68] = hashlib.sha256(target).digest()
            digests_updated += 1
        position += size
        if not more:
            break
    require(position == control_end and digests_updated == 1, 'Unexpected control record chain or digest count')
    decoded, readback = decode_fself(bytes(candidate))
    require(decoded == target, 'Decoded FSELF differs from requested ELF')
    dump_view = audit_dump_view(bytes(candidate))
    require(dump_view['status'] == 'PASS_STATIC_DUMP_VIEW', f"Mirrored ELF verification failed: {dump_view['failures']}")
    require(candidate[header_length:header_length + prefix_size] == target[:prefix_size], 'Mirrored header/program table mismatch')
    require([d['offset'] for d in readback['segments']] == [ph[1] for ph in headers], 'Decoded segment order or ELF offsets changed')
    report = {'status': 'STATIC_VERIFIED_DIAGNOSTIC_ONLY', 'source_self': str(SOURCE_SELF), 'source_self_sha256': SELF_SHA256, 'source_elf': str(SOURCE_ELF), 'source_elf_sha256': ELF_SHA256, 'input_elf': str(elf_path), 'input_elf_sha256': sha(target), 'output_self': str(output), 'output_self_sha256': sha(candidate), 'output_bytes': len(candidate), 'declared_self_size': declared_self_size, 'metadata_offset_relative': metadata_relative, 'metadata_absolute_start': metadata_absolute, 'header_length': header_length, 'mirrored_elf_prefix_bytes': first_elf_payload, 'descriptor_order_preserved': True, 'program_headers_byte_identical_source': True, 'physical_segment_order': placement_order, 'allowed_changes': [{'offset': start, 'length': end - start} for start, end in allowed], 'actual_changes': [{'offset': start, 'length': end - start, 'before': original_elf[start:end].hex(), 'after': target[start:end].hex()} for start, end in differences], 'segments': rows, 'container_readback': readback, 'dump_view': dump_view, 'runtime_tested': False, 'bootability_verified': False, 'original_retail_authentication_valid': False, 'requires': 'A compatible unsigned SELF environment; original authentication is not claimed.'}
    with output.open('xb') as handle:
        handle.write(candidate)
    disk = output.read_bytes()
    require(sha(disk) == report['output_self_sha256'] and decode_fself(disk)[0] == target, 'Disk readback mismatch')
    require(audit_dump_view(disk)['status'] == 'PASS_STATIC_DUMP_VIEW', 'Disk mirrored ELF verification failed')
    with report_path.open('x', encoding='utf-8') as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    print(json.dumps({'output': str(output), 'report': str(report_path), 'sha256': report['output_self_sha256'], 'bytes': len(candidate), 'changed_elf_spans': len(differences), 'runtime_tested': False, 'bootability_verified': False}, ensure_ascii=False, indent=2))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--allow-range', type=parse_range, action='append', default=[], metavar='START:LENGTH', help='Approved fixed-size ELF file-offset range; repeatable')
    args = parser.parse_args()
    report_path = args.report or args.output.with_suffix(args.output.suffix + '.json')
    build(args.elf.resolve(), args.output.resolve(), report_path.resolve(), args.allow_range)
if __name__ == '__main__':
    raise SystemExit('Use package_complete_native_module_20261205.py for the exact typed ABS32 gates.')
