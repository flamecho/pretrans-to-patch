from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
import hashlib
import json
import struct
from pathlib import Path
import lz4.block
ROOT = Path(_ptp_config.value('input_eca897afe1'))
SOURCE_MAIN = ROOT / 'reports' / 'extraction_reaudit' / 'main'
CANDIDATE_MAIN = ROOT / 'stage_static_native_context_2026-12-01_v3' / 'main'
OUTPUT_ROOT = ROOT / 'stage_switch_ips32_2026-12-01_v4'
PATCHSET_NAME = 'sins-of-kaleido-zh-cn'
TITLE_ID = '010090802801A000'
EXPECTED_SOURCE_SHA256 = '996d0db5520970108648dfd12177b6b10366e5f1d73388a58f6cf0c3b526e477'
EXPECTED_CANDIDATE_SHA256 = '72267835331424584b37c6943ba94c4e2f51bdeb04ac24c59f449557af510902'
EXPECTED_BUILD_ID = bytes.fromhex('aef1fb44a4223fba3cc364199ce3aa6700000000000000000000000000000000')
NSO_HEADER_SIZE = 256
IPS_OFFSET_ADJUSTMENT = 256
IPS32_MAGIC = b'IPS32'
IPS32_END = b'EEOF'
UINT32_MAX = 4294967295
UINT16_MAX = 65535

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def load_nso(path: Path, expected_sha256: str) -> dict:
    raw = path.read_bytes()
    actual_sha256 = sha256_bytes(raw)
    if actual_sha256 != expected_sha256:
        raise ValueError(f'Unexpected NSO input hash for {path}: {actual_sha256}')
    if len(raw) < NSO_HEADER_SIZE or raw[:4] != b'NSO0':
        raise ValueError(f'Input is not a complete NSO: {path}')
    build_id = raw[64:96]
    if build_id != EXPECTED_BUILD_ID:
        raise ValueError(f'Unexpected Build ID in {path}: {build_id.hex()}')
    flags = struct.unpack_from('<I', raw, 12)[0]
    segments = []
    file_ranges = []
    memory_ranges = []
    image_size = 0
    image_segments = []
    for index, header_offset in enumerate((16, 32, 48)):
        file_offset, memory_offset, memory_size = struct.unpack_from('<III', raw, header_offset)
        compressed_size = struct.unpack_from('<I', raw, 96 + index * 4)[0]
        compressed = bool(flags & 1 << index)
        payload_size = compressed_size if compressed else memory_size
        file_end = file_offset + payload_size
        memory_end = memory_offset + memory_size
        if not memory_size or file_offset < NSO_HEADER_SIZE:
            raise ValueError(f'Invalid NSO segment {index} in {path}')
        if file_end > len(raw) or file_end < file_offset:
            raise ValueError(f'NSO segment {index} exceeds the file in {path}')
        payload = raw[file_offset:file_end]
        if compressed:
            segment_data = lz4.block.decompress(payload, uncompressed_size=memory_size)
        else:
            segment_data = payload
        if len(segment_data) != memory_size:
            raise ValueError(f'NSO segment {index} has an invalid size in {path}')
        hash_checked = bool(flags & 8 << index)
        stored_hash = raw[160 + index * 32:192 + index * 32]
        actual_segment_hash = hashlib.sha256(segment_data).digest()
        if hash_checked and stored_hash != actual_segment_hash:
            raise ValueError(f'NSO segment {index} SHA-256 mismatch in {path}')
        file_ranges.append((file_offset, file_end, index))
        memory_ranges.append((memory_offset, memory_end, index))
        image_segments.append((memory_offset, segment_data))
        image_size = max(image_size, memory_end)
        segments.append({'index': index, 'file_offset': file_offset, 'file_size': payload_size, 'memory_offset': memory_offset, 'memory_size': memory_size, 'compressed': compressed, 'hash_checked': hash_checked, 'sha256': actual_segment_hash.hex()})
    for ranges, label in ((file_ranges, 'file'), (memory_ranges, 'memory')):
        ordered = sorted(ranges)
        for previous, current in zip(ordered, ordered[1:]):
            if current[0] < previous[1]:
                raise ValueError(f'Overlapping NSO {label} segments in {path}: {previous[2]} and {current[2]}')
    image = bytearray(image_size)
    for memory_offset, segment_data in image_segments:
        image[memory_offset:memory_offset + len(segment_data)] = segment_data
    return {'raw': raw, 'sha256': actual_sha256, 'build_id': build_id, 'flags': flags, 'image': bytes(image), 'segments': segments}

def changed_runs(source: bytes, target: bytes):
    if len(source) != len(target):
        raise ValueError('Mapped source and candidate images differ in size')
    cursor = 0
    while cursor < len(source):
        while cursor < len(source) and source[cursor] == target[cursor]:
            cursor += 1
        if cursor == len(source):
            break
        start = cursor
        while cursor < len(source) and source[cursor] != target[cursor]:
            cursor += 1
        yield (start, target[start:cursor])

def make_ips32_records(source_image: bytes, candidate_image: bytes) -> list[dict]:
    records = []
    for image_offset, changed_data in changed_runs(source_image, candidate_image):
        consumed = 0
        while consumed < len(changed_data):
            chunk = changed_data[consumed:consumed + UINT16_MAX]
            mapped_offset = image_offset + consumed
            patch_offset = mapped_offset + IPS_OFFSET_ADJUSTMENT
            patch_end = patch_offset + len(chunk)
            if patch_offset > UINT32_MAX or patch_end > UINT32_MAX + 1:
                raise ValueError(f'IPS32 offset is out of range: {patch_offset:#x}')
            if patch_offset < NSO_HEADER_SIZE:
                raise ValueError(f'IPS32 record intersects protected NSO header: {patch_offset:#x}')
            if struct.pack('>I', patch_offset) == IPS32_END:
                raise ValueError('IPS32 record offset collides with the end marker')
            records.append({'patch_offset': patch_offset, 'mapped_offset': mapped_offset, 'data': chunk})
            consumed += len(chunk)
    return records

def encode_ips32(records: list[dict]) -> bytes:
    output = bytearray(IPS32_MAGIC)
    previous_end = -1
    for record in records:
        patch_offset = record['patch_offset']
        data = record['data']
        if not data or len(data) > UINT16_MAX:
            raise ValueError('IPS32 records must contain 1–65535 bytes')
        if patch_offset <= previous_end:
            raise ValueError('IPS32 records overlap or are not strictly ordered')
        output.extend(patch_offset.to_bytes(4, 'big'))
        output.extend(len(data).to_bytes(2, 'big'))
        output.extend(data)
        previous_end = patch_offset + len(data) - 1
    output.extend(IPS32_END)
    return bytes(output)

def parse_ips32(data: bytes) -> list[tuple[int, bytes]]:
    if not data.startswith(IPS32_MAGIC):
        raise ValueError('Patch does not use the IPS32 magic')
    records = []
    cursor = len(IPS32_MAGIC)
    previous_end = -1
    while True:
        if cursor + len(IPS32_END) > len(data):
            raise ValueError('IPS32 patch has no complete end marker')
        if data[cursor:cursor + len(IPS32_END)] == IPS32_END:
            cursor += len(IPS32_END)
            break
        if cursor + 6 > len(data):
            raise ValueError('Truncated IPS32 record header')
        patch_offset = int.from_bytes(data[cursor:cursor + 4], 'big')
        record_size = int.from_bytes(data[cursor + 4:cursor + 6], 'big')
        cursor += 6
        if record_size == 0:
            raise ValueError('Unexpected RLE record in literal-only IPS32 patch')
        record_end = cursor + record_size
        if record_end > len(data):
            raise ValueError('Truncated IPS32 record payload')
        payload = data[cursor:record_end]
        cursor = record_end
        if patch_offset <= previous_end:
            raise ValueError('IPS32 records overlap or are not strictly ordered')
        previous_end = patch_offset + len(payload) - 1
        records.append((patch_offset, payload))
    if cursor != len(data):
        raise ValueError('Unexpected bytes after IPS32 end marker')
    return records

def apply_like_atmosphere(source_image: bytes, records: list[tuple[int, bytes]]) -> bytes:
    mapped_module = bytearray(source_image)
    mapped_size = len(mapped_module)
    protected_size = NSO_HEADER_SIZE
    offset = IPS_OFFSET_ADJUSTMENT
    for patch_offset, payload in records:
        patch_size = len(payload)
        if patch_offset < protected_size:
            if patch_offset + patch_size > protected_size:
                diff = protected_size - patch_offset
                patch_offset += diff
                payload = payload[diff:]
                patch_size -= diff
            else:
                continue
        patch_offset -= offset
        if patch_offset > mapped_size or patch_offset + patch_size > mapped_size:
            raise ValueError('IPS32 record exceeds the mapped module size')
        mapped_module[patch_offset:patch_offset + patch_size] = payload
    return bytes(mapped_module)

def short_build_id(build_id: bytes) -> str:
    if len(build_id) != 32:
        raise ValueError('Build ID must contain exactly 32 bytes')
    trimmed = build_id.rstrip(b'\x00')
    if not trimmed:
        raise ValueError('Build ID cannot be all zeroes')
    return trimmed.hex()

def build() -> dict:
    if OUTPUT_ROOT.exists():
        raise FileExistsError(f'Refusing to overwrite existing output: {OUTPUT_ROOT}')
    source = load_nso(SOURCE_MAIN, EXPECTED_SOURCE_SHA256)
    candidate = load_nso(CANDIDATE_MAIN, EXPECTED_CANDIDATE_SHA256)
    if source['build_id'] != candidate['build_id']:
        raise ValueError('Source and candidate Build IDs differ')
    if source['flags'] != candidate['flags']:
        raise ValueError('Source and candidate NSO flags differ')
    source_layout = [(segment['memory_offset'], segment['memory_size']) for segment in source['segments']]
    candidate_layout = [(segment['memory_offset'], segment['memory_size']) for segment in candidate['segments']]
    if source_layout != candidate_layout:
        raise ValueError('Source and candidate NSO segment mappings differ')
    if source['image'] == candidate['image']:
        raise ValueError('Source and candidate mapped images are identical')
    records = make_ips32_records(source['image'], candidate['image'])
    patch_data = encode_ips32(records)
    readback_records = parse_ips32(patch_data)
    if len(readback_records) != len(records):
        raise ValueError('IPS32 record count failed readback')
    for patch_offset, payload in readback_records:
        if patch_offset < NSO_HEADER_SIZE:
            raise ValueError('IPS32 record reaches the protected header')
        mapped_offset = patch_offset - IPS_OFFSET_ADJUSTMENT
        if mapped_offset < 0 or mapped_offset + len(payload) > len(source['image']):
            raise ValueError('IPS32 record maps outside the loaded NSO image')
    applied = apply_like_atmosphere(source['image'], readback_records)
    if applied != candidate['image']:
        mismatch = next((index for index, (actual, expected) in enumerate(zip(applied, candidate['image'])) if actual != expected))
        raise ValueError(f'IPS32 application readback differs at {mismatch:#x}')
    changed_byte_count = sum((left != right for left, right in zip(source['image'], candidate['image'])))
    ranges = [{'mapped_start': record['mapped_offset'], 'mapped_end_exclusive': record['mapped_offset'] + len(record['data']), 'ips32_start': record['patch_offset'], 'length': len(record['data'])} for record in records]
    filename = f"{short_build_id(source['build_id'])}.ips"
    patch_relative_path = Path('atmosphere') / 'exefs_patches' / PATCHSET_NAME / filename
    manifest = {'schema_version': 1, 'title_id': TITLE_ID, 'platform': 'Nintendo Switch', 'patch_format': {'container': 'Atmosphere ExeFS IPS32', 'magic': IPS32_MAGIC.decode('ascii'), 'end_marker': IPS32_END.decode('ascii'), 'filename_extension': '.ips', 'offset_encoding': '32-bit big-endian', 'record_size_encoding': '16-bit big-endian', 'rle_records': False, 'build_id_filename': filename}, 'source_main': {'path': str(SOURCE_MAIN), 'sha256': source['sha256'], 'size': len(source['raw'])}, 'candidate_main': {'path': str(CANDIDATE_MAIN), 'sha256': candidate['sha256'], 'size': len(candidate['raw'])}, 'build_id': source['build_id'].hex(), 'mapped_image': {'size': len(source['image']), 'source_sha256': sha256_bytes(source['image']), 'candidate_sha256': sha256_bytes(candidate['image']), 'changed_bytes': changed_byte_count, 'changed_ranges': len(ranges), 'minimum_mapped_offset': min((item['mapped_start'] for item in ranges)), 'maximum_mapped_offset_exclusive': max((item['mapped_end_exclusive'] for item in ranges)), 'loader_offset_adjustment': IPS_OFFSET_ADJUSTMENT, 'ips32_offsets_are_mapped_offsets_plus': IPS_OFFSET_ADJUSTMENT}, 'nso_segments': {'source_flags': f"0x{source['flags']:08x}", 'candidate_flags': f"0x{candidate['flags']:08x}", 'source': source['segments'], 'candidate': candidate['segments']}, 'patch_file': {'path': patch_relative_path.as_posix(), 'size': len(patch_data), 'sha256': sha256_bytes(patch_data), 'record_count': len(records), 'minimum_ips32_offset': min((item['patch_offset'] for item in records)), 'maximum_ips32_offset_exclusive': max((item['patch_offset'] + len(item['data']) for item in records)), 'record_ranges': ranges}, 'verification': {'source_and_candidate_build_id_match': True, 'source_and_candidate_segment_layout_match': True, 'all_enabled_source_segment_hashes_verified': True, 'all_enabled_candidate_segment_hashes_verified': True, 'ips32_roundtrip_equals_candidate_mapped_image': True, 'ips32_records_ordered_nonoverlapping_and_in_bounds': True, 'ips32_records_avoid_protected_header': True, 'runtime_tested': False}}
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=False)
    patch_path = OUTPUT_ROOT / patch_relative_path
    patch_path.parent.mkdir(parents=True, exist_ok=True)
    patch_path.write_bytes(patch_data)
    if patch_path.read_bytes() != patch_data:
        raise ValueError('Written IPS32 file differs from the generated patch')
    manifest_path = OUTPUT_ROOT / 'ips32_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    manifest_readback = json.loads(manifest_path.read_text(encoding='utf-8'))
    if sha256_file(patch_path) != manifest_readback['patch_file']['sha256']:
        raise ValueError('Staged IPS32 patch hash does not match its manifest')
    staged_records = parse_ips32(patch_path.read_bytes())
    if apply_like_atmosphere(source['image'], staged_records) != candidate['image']:
        raise ValueError('Staged IPS32 patch failed full image readback')
    return {'output_root': str(OUTPUT_ROOT), 'patch_path': str(patch_path), 'manifest_path': str(manifest_path), 'patch_sha256': manifest['patch_file']['sha256'], 'patch_size': manifest['patch_file']['size'], 'record_count': manifest['patch_file']['record_count'], 'changed_bytes': changed_byte_count, 'mapped_image_size': len(source['image']), 'runtime_tested': False}
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
