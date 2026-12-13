from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import unicodedata
ROOT = Path(_ptp_config.value('input_7bde765339'))
REPO_TOOLS = Path(_ptp_config.value('input_27e49becce'))
sys.path.insert(0, str(REPO_TOOLS))
from kaleido_native_tables import literals, memory_image
MAIN_SOURCE = ROOT / 'reports' / 'extraction_reaudit' / 'main'
METADATA_SOURCE = ROOT / 'source_unpack' / 'source_assets' / 'Data' / 'Managed' / 'Metadata' / 'global-metadata.dat'
ARRAYS_PATH = ROOT / 'reports' / 'extraction_reaudit' / 'extract_input' / 'native_all_arrays.json'
STRING_ARRAYS_PATH = ROOT / 'reports' / 'extraction_reaudit' / 'extract_input' / 'native_string_arrays.json'
NAMEPLATE_PATH = ROOT / 'reports' / 'nameplate_zh.json'
NONSTORY_PATH = ROOT / 'reports' / 'nonstory_translation_candidates.json'
OUTPUT_ROOT = ROOT / 'stage_static_native_2026-11-30'
ACTOR_ARRAY_PC = 35813324
SYSTEM_ARRAY_PC = 35842664
NAME_ENTRY_ARRAY_PC = 36006128
LITERAL_POOL_START = 112604248
LITERAL_POOL_END = 112608920

def decode_text_token(value: int, text_count: int) -> int | None:
    if value & 18446744073172680705 != 2684354561:
        return None
    index = (value & 536870911) >> 1
    return index if index < text_count else None

def trace_stores(nso: bytes, text_count: int):
    import lz4.block
    image = bytearray(memory_image(nso))
    if nso[:4] != b'NSO0':
        raise ValueError('Input main is not an NSO')
    start, end = (25165824, 41943040)
    if end > len(image):
        raise ValueError('NSO memory image is shorter than the analyzed code region')
    registers: dict[int, object] = {}
    sources: dict[int, dict | None] = {}
    register_defs: dict[int, dict | None] = {}
    arrays: dict[int, dict] = {}
    literal_loads: dict[int, list[dict]] = defaultdict(list)
    base_memory_loads: dict[int, list[dict]] = defaultdict(list)
    memory_accesses: set[int] = set()
    current: int | None = None

    def plus(value: object, offset: int) -> object:
        if isinstance(value, int):
            return value + offset
        if isinstance(value, tuple) and value[0] == 'arr':
            return (value[0], value[1], value[2] + offset)
        return None

    def load(address: object) -> tuple[object, int | None]:
        if not isinstance(address, int) or not 0 <= address <= len(image) - 8:
            return (None, None)
        value = struct.unpack_from('<Q', image, address)[0]
        token = decode_text_token(value, text_count)
        if token is not None:
            return (('str', token), address)
        return (value, None)

    def record_store(address: object, value: object, pc: int, literal_source: dict | None) -> None:
        if not (isinstance(address, tuple) and address[0] == 'arr' and isinstance(value, tuple) and (value[0] == 'str')):
            return
        array_index, offset = address[1:]
        if offset < 32 or (offset - 32) % 8:
            return
        slot = (offset - 32) // 8
        target = arrays[array_index]['stores'].setdefault(slot, [])
        target.append({'store_pc': pc, 'literal_address': literal_source['literal_address'] if literal_source else None, 'literal_load_pc': literal_source['literal_load_pc'] if literal_source else None, 'literal_base_register': literal_source['base_register'] if literal_source else None, 'literal_base_address': literal_source['base_address'] if literal_source else None, 'literal_base_definition': literal_source['base_definition'] if literal_source else None, 'literal_load_offset': literal_source['load_offset'] if literal_source else None, 'literal_id': value[1]})
    for instruction_index in range((end - start) // 4):
        pc = start + instruction_index * 4
        word = struct.unpack_from('<I', image, pc)[0]
        rd, rn = (word & 31, word >> 5 & 31)
        if word & 2667577344 == 2415919104:
            immediate = (word >> 5 & 524287) * 4 + (word >> 29 & 3)
            if immediate & 1 << 20:
                immediate -= 1 << 21
            registers[rd] = (pc & ~4095) + (immediate << 12)
            sources[rd] = None
            register_defs[rd] = {'kind': 'adrp', 'pc': pc, 'value': registers[rd]}
        elif word & 2130706432 == 285212672:
            immediate = word >> 10 & 4095
            if word & 1 << 22:
                immediate <<= 12
            registers[rd] = plus(registers.get(rn), immediate)
            sources[rd] = None
            parent = register_defs.get(rn)
            register_defs[rd] = {'kind': 'add', 'pc': pc, 'value': registers[rd], 'parent': parent} if parent else None
        elif word & 2139095040 == 1384120320:
            registers[rd] = (word >> 5 & 65535) << (word >> 21 & 3) * 16
            sources[rd] = None
            register_defs[rd] = None
        elif word & 2139095040 == 1920991232:
            shift = (word >> 21 & 3) * 16
            old = registers.get(rd)
            registers[rd] = old & ~(65535 << shift) | (word >> 5 & 65535) << shift if isinstance(old, int) else None
            sources[rd] = None
            register_defs[rd] = None
        elif word & 2145452000 == 704644064:
            rm = word >> 16 & 31
            registers[rd] = 0 if rm == 31 else registers.get(rm)
            sources[rd] = None if rm == 31 else sources.get(rm)
            register_defs[rd] = None if rm == 31 else register_defs.get(rm)
        elif word & 4290772992 == 4181721088:
            address = plus(registers.get(rn), (word >> 10 & 4095) * 8)
            if isinstance(address, int):
                memory_accesses.add(address)
            base_definition = register_defs.get(rn)
            if isinstance(address, int) and 0 <= address <= len(image) - 8 and base_definition and (base_definition.get('kind') in ('adrp', 'load')):
                base_memory_loads[base_definition['pc']].append({'load_pc': pc, 'register': rd, 'base_register': rn, 'address': address, 'byte_offset': (word >> 10 & 4095) * 8, 'raw_value': struct.unpack_from('<Q', image, address)[0]})
            registers[rd], literal_address = load(address)
            if literal_address is not None:
                load_trace = {'load_pc': pc, 'register': rd, 'base_register': rn, 'base_address': registers.get(rn), 'byte_offset': (word >> 10 & 4095) * 8, 'base_definition': base_definition}
                literal_loads[literal_address].append(load_trace)
                sources[rd] = {'literal_address': literal_address, 'literal_load_pc': pc, 'base_register': rn, 'base_address': registers.get(rn), 'base_definition': base_definition, 'load_offset': (word >> 10 & 4095) * 8}
                register_defs[rd] = {'kind': 'literal_token', 'pc': pc, **load_trace}
            else:
                sources[rd] = None
                register_defs[rd] = {'kind': 'load', 'pc': pc, 'source_address': address, 'value': registers[rd], 'base_definition': base_definition} if isinstance(registers.get(rd), int) else None
        elif word & 4290772992 == 4177526784:
            address = plus(registers.get(rn), (word >> 10 & 4095) * 8)
            if isinstance(address, int):
                memory_accesses.add(address)
            record_store(address, registers.get(rd), pc, sources.get(rd))
        elif word & 4292873216 == 4160752640:
            immediate = word >> 12 & 511
            if immediate & 256:
                immediate -= 512
            address = plus(registers.get(rn), immediate)
            if isinstance(address, int):
                memory_accesses.add(address)
            record_store(address, registers.get(rd), pc, sources.get(rd))
            registers[rn] = address
            sources[rn] = None
        elif word & 4227858432 == 2483027968:
            immediate = word & 67108863
            if immediate & 1 << 25:
                immediate -= 1 << 26
            target = pc + immediate * 4
            size = registers.get(1)
            for register in range(19):
                registers.pop(register, None)
                sources.pop(register, None)
                register_defs.pop(register, None)
            if target == 5635920 and isinstance(size, int) and (1 <= size <= 1000000):
                current = len(arrays)
                arrays[current] = {'pc': pc, 'size': size, 'values': {}, 'stores': {}}
                registers[0] = ('arr', current, 0)
                register_defs[0] = None
        elif word & 4294966303 == 3596550144:
            registers.clear()
            sources.clear()
            register_defs.clear()
    by_pc = {}
    for item in arrays.values():
        by_pc[item['pc']] = item
    return (image, by_pc, literal_loads, base_memory_loads, memory_accesses)

def load_inputs():
    metadata = METADATA_SOURCE.read_bytes()
    strings = literals(metadata)
    arrays = json.loads(ARRAYS_PATH.read_text(encoding='utf-8'))
    nameplates = json.loads(NAMEPLATE_PATH.read_text(encoding='utf-8'))
    nonstory = json.loads(NONSTORY_PATH.read_text(encoding='utf-8'))
    return (metadata, strings, arrays, nameplates, nonstory)

def normalize_nameplate_key(value):
    normalized = re.sub('\\s+', '', unicodedata.normalize('NFKC', value))
    for alias in ('{GivenName}', 'ヨルカ', 'Yolca'):
        normalized = normalized.replace(alias, '{PLAYER_GIVEN}')
    return normalized

def target_slots(arrays, nameplates, nonstory, default_name_target=None):
    native_by_pc = {array['pc']: array for array in arrays}
    actor = native_by_pc[ACTOR_ARRAY_PC]
    actor_translations = nameplates['translations']
    normalized_nameplate_candidates = defaultdict(set)
    for source, target in actor_translations.items():
        normalized_nameplate_candidates[normalize_nameplate_key(source)].add(target)
    actor_slots = []
    for slot in range(0, actor['size'], 3):
        source = actor['values'].get(str(slot))
        target = actor_translations.get(source)
        if target is None:
            candidates = normalized_nameplate_candidates.get(normalize_nameplate_key(source or ''))
            if not candidates:
                continue
            if len(candidates) != 1:
                raise ValueError(f'Ambiguous normalized nameplate key at {slot}: {source!r}')
            target = next(iter(candidates))
            if '{GivenName}' in (source or ''):
                if not default_name_target or target.count(default_name_target) != source.count('{GivenName}'):
                    raise ValueError(f'Default-name macro cannot be restored at {slot}: {source!r} -> {target!r}')
                target = target.replace(default_name_target, '{GivenName}')
        actor_slots.append({'array_pc': ACTOR_ARRAY_PC, 'slot': slot, 'source': source, 'target': target, 'kind': 'dialogue_nameplate', 'translation_match': 'exact' if source in actor_translations else 'nfkc_whitespace_default_name'})
    system = native_by_pc[SYSTEM_ARRAY_PC]
    prompts = nonstory['confirmed_visible']['native_system_prompts']['items']
    prompt_slots = []
    for item in prompts:
        slot = item['simplified_field_index']
        source = item['source_ja']
        target = item['draft_zh']
        if system['values'].get(str(slot)) != item['current_simplified_value']:
            raise ValueError(f'System field changed at slot {slot}: {item!r}')
        prompt_slots.append({'array_pc': SYSTEM_ARRAY_PC, 'slot': slot, 'source': item['current_simplified_value'], 'display_source': source, 'target': target, 'kind': 'system_prompt'})
    default_name_slots = []
    if default_name_target is not None:
        name_entry = native_by_pc[NAME_ENTRY_ARRAY_PC]
        source = name_entry['values'].get('0')
        if source != 'ヨルカ':
            raise ValueError(f'Unexpected default name initializer at {NAME_ENTRY_ARRAY_PC:#x}/0: {source!r}')
        default_name_slots.append({'array_pc': NAME_ENTRY_ARRAY_PC, 'slot': 0, 'source': source, 'target': default_name_target, 'kind': 'default_name_initialization', 'translation_match': 'sqlite'})
    return actor_slots + prompt_slots + default_name_slots

def metadata_with_literals(metadata: bytes, new_values: list[str]):
    header = list(struct.unpack_from('<11I', metadata))
    table_offset, table_size, table_count, data_offset, data_size, entry_count = header[2:8]
    if table_size != table_count * 4 or table_count != entry_count + 1:
        raise ValueError('Unexpected source metadata literal table header')
    old_offsets = list(struct.unpack_from(f'<{table_count}I', metadata, table_offset))
    old_data = metadata[data_offset:data_offset + data_size]
    if len(old_data) != data_size or old_offsets[-1] != data_size:
        raise ValueError('Source metadata literal data table is truncated')
    string_ids = {}
    for index, (begin, end) in enumerate(zip(old_offsets, old_offsets[1:])):
        value = old_data[begin:end].decode('utf-8')
        string_ids.setdefault(value, index)
    appended_values = []
    for value in new_values:
        if value not in string_ids:
            string_ids[value] = entry_count + len(appended_values)
            appended_values.append(value)
    expanded_data = bytearray(old_data)
    expanded_offsets = list(old_offsets)
    for value in appended_values:
        expanded_data.extend(value.encode('utf-8'))
        expanded_offsets.append(len(expanded_data))
    output = bytearray(metadata)
    while len(output) % 4:
        output.append(0)
    new_table_offset = len(output)
    output.extend(struct.pack(f'<{len(expanded_offsets)}I', *expanded_offsets))
    while len(output) % 4:
        output.append(0)
    new_data_offset = len(output)
    output.extend(expanded_data)
    struct.pack_into('<6I', output, 8, new_table_offset, len(expanded_offsets) * 4, len(expanded_offsets), new_data_offset, len(expanded_data), len(expanded_offsets) - 1)
    readback = literals(bytes(output))
    if readback[:len(old_offsets) - 1] != literals(metadata):
        raise ValueError('Appending literals changed existing literal values')
    if any((readback[string_ids[value]] != value for value in new_values)):
        raise ValueError('Appended metadata literal failed readback')
    return (bytes(output), string_ids, appended_values)

def rebuild_nso(original: bytes, image: bytearray):
    import lz4.block
    if original[:4] != b'NSO0':
        raise ValueError('Input is not an NSO')
    flags = struct.unpack_from('<I', original, 12)[0]
    header = bytearray(original[:256])
    module_name_offset = struct.unpack_from('<I', original, 28)[0]
    module_name_size = struct.unpack_from('<I', original, 44)[0]
    module_name = original[module_name_offset:module_name_offset + module_name_size]
    if len(module_name) != module_name_size:
        raise ValueError('NSO module name points outside the file')
    segments = []
    for index, (file_pos, mem_pos, size_pos, compressed_pos) in enumerate(((16, 20, 24, 96), (32, 36, 40, 100), (48, 52, 56, 104))):
        file_offset, memory_offset, size = struct.unpack_from('<III', original, file_pos)
        compressed_size = struct.unpack_from('<I', original, compressed_pos)[0]
        if not size:
            segments.append((index, memory_offset, b'', False, 0))
            continue
        is_compressed = bool(flags >> index & 1)
        stored_size = compressed_size if is_compressed else size
        packed = original[file_offset:file_offset + stored_size]
        if len(packed) != stored_size:
            raise ValueError(f'NSO segment {index} is truncated')
        raw = lz4.block.decompress(packed, uncompressed_size=size) if is_compressed else packed
        if len(raw) != size:
            raise ValueError(f'NSO segment {index} uncompressed length mismatch')
        if memory_offset + size > len(image):
            raise ValueError(f'NSO segment {index} exceeds memory image')
        raw_after = bytes(image[memory_offset:memory_offset + size])
        segments.append((index, memory_offset, raw_after, is_compressed, size))
    compressed = {index: lz4.block.compress(raw, store_size=False, mode='high_compression', compression=12) if is_compressed else raw for index, _mem, raw, is_compressed, _size in segments if raw}
    output = bytearray(header)
    output.extend(module_name)
    file_offsets = {}
    for index, _mem, _raw, _is_compressed, _size in segments:
        if not _size:
            file_offsets[index] = 0
            continue
        while len(output) % 4096:
            output.append(0)
        file_offsets[index] = len(output)
        output.extend(compressed[index])
    for index, (file_pos, compressed_pos) in enumerate(((16, 96), (32, 100), (48, 104))):
        struct.pack_into('<I', header, file_pos, file_offsets[index])
        if index in compressed:
            struct.pack_into('<I', header, compressed_pos, len(compressed[index]))
    for index, (_mem, raw) in enumerate((item[1:3] for item in segments)):
        if raw:
            header[160 + index * 32:192 + index * 32] = hashlib.sha256(raw).digest()
        else:
            header[160 + index * 32:192 + index * 32] = bytes(32)
    output[:256] = header
    return bytes(output)

def encode_adrp(pc: int, target_page: int, register: int) -> int:
    if target_page & 4095:
        raise ValueError(f'ADRP target is not page-aligned: {target_page:#x}')
    page_delta = target_page - (pc & ~4095) >> 12
    if not -(1 << 20) <= page_delta < 1 << 20:
        raise ValueError(f'ADRP target is out of range: pc={pc:#x}, target={target_page:#x}')
    immediate = page_delta & 2097151
    return 2415919104 | (immediate & 3) << 29 | (immediate >> 2 & 524287) << 5 | register

def encode_ldr_offset(instruction: int, byte_offset: int) -> int:
    if instruction & 4290772992 != 4181721088:
        raise ValueError(f'Expected 64-bit unsigned-offset LDR, got {instruction:#010x}')
    if byte_offset < 0 or byte_offset % 8 or byte_offset // 8 > 4095:
        raise ValueError(f'LDR offset is not encodable: {byte_offset:#x}')
    return instruction & ~(4095 << 10) | byte_offset // 8 << 10

def verify_literal_pool_safety(nso: bytes, image: bytearray):
    if LITERAL_POOL_START % 8 or LITERAL_POOL_END <= LITERAL_POOL_START:
        raise ValueError('Literal token pool bounds are invalid')
    if (LITERAL_POOL_END - LITERAL_POOL_START) % 8:
        raise ValueError('Literal token pool size is not qword-aligned')
    if LITERAL_POOL_END > len(image) or any(image[LITERAL_POOL_START:LITERAL_POOL_END]):
        raise ValueError('Literal token pool is not an empty zero-filled region')
    segments = [struct.unpack_from('<II', nso, offset + 4) for offset in (16, 32, 48)]
    if not any((LITERAL_POOL_START >= memory_offset and LITERAL_POOL_END <= memory_offset + size for memory_offset, size in segments)):
        raise ValueError('Literal token pool is not contained in a loaded NSO segment')
    code_size = struct.unpack_from('<I', nso, 24)[0]
    if code_size > len(image) or code_size % 4:
        raise ValueError('NSO code segment size is invalid')
    code_pages = {LITERAL_POOL_START & ~4095, LITERAL_POOL_END - 1 & ~4095}
    for pc in range(0, code_size, 4):
        instruction = struct.unpack_from('<I', image, pc)[0]
        opcode = instruction & 2667577344
        if opcode == 2415919104:
            immediate = (instruction >> 5 & 524287) << 2 | instruction >> 29 & 3
            if immediate & 1 << 20:
                immediate -= 1 << 21
            target_page = (pc & ~4095) + (immediate << 12)
            if target_page in code_pages:
                raise ValueError(f'Code already references token-pool page {target_page:#x}')
        elif opcode == 268435456:
            immediate = (instruction >> 5 & 524287) << 2 | instruction >> 29 & 3
            if immediate & 1 << 20:
                immediate -= 1 << 21
            target = pc + immediate
            if LITERAL_POOL_START <= target < LITERAL_POOL_END:
                raise ValueError(f'Code already references token-pool address {target:#x}')
        elif instruction & 989855744 == 402653184:
            immediate = instruction >> 5 & 524287
            if immediate & 1 << 18:
                immediate -= 1 << 19
            target = pc + (immediate << 2)
            if LITERAL_POOL_START <= target < LITERAL_POOL_END:
                raise ValueError(f'Code already has a literal load from token pool {target:#x}')

def _build_legacy(output_root: Path):
    metadata, strings, arrays, nameplates, nonstory = load_inputs()
    nso = MAIN_SOURCE.read_bytes()
    if nso[64:80].hex().lower() != 'aef1fb44a4223fba3cc364199ce3aa67':
        raise ValueError('Unexpected NSO Build ID')
    image, traced_arrays, literal_loads, memory_accesses = trace_stores(nso, len(strings))
    slots = target_slots(arrays, nameplates, nonstory)
    target_by_id: dict[int, list[dict]] = defaultdict(list)
    target_literal_values = []
    for item in slots:
        item['store_traces'] = traced_arrays.get(item['array_pc'], {}).get('stores', {}).get(item['slot'], [])
        if not item['store_traces']:
            raise ValueError(f'No native literal store trace: {item!r}')
        current_id = item['store_traces'][0]['literal_id']
        if strings[current_id] != item['source']:
            raise ValueError(f"Traced literal does not match source array text: slot={item['slot']} source={item['source']!r} id={current_id} literal={strings[current_id]!r}")
        item['source_id'] = current_id
        for trace in item['store_traces']:
            if trace['literal_id'] != current_id:
                raise ValueError(f'Literal trace ID mismatch: {item!r} / {trace!r}')
            if trace['literal_address'] is None:
                raise ValueError(f'Literal trace has no source address: {item!r} / {trace!r}')
        item['literal_address'] = item['store_traces'][0]['literal_address']
        if any((trace['literal_address'] != item['literal_address'] for trace in item['store_traces'])):
            raise ValueError(f'Multiple literal pool addresses for a slot: {item!r}')
        target_by_id[item['source_id']].append(item)
        target_literal_values.append(item['target'])
    usage_by_address = defaultdict(set)
    for array in traced_arrays.values():
        for slot, traces in array['stores'].items():
            for trace in traces:
                if trace['literal_address'] is not None:
                    usage_by_address[trace['literal_address']].add((array['pc'], slot, trace['literal_id']))
    shared_address_uses = []
    for item in slots:
        uses = sorted(usage_by_address[item['literal_address']])
        target_uses = [use for use in uses if use[:2] == (item['array_pc'], item['slot'])]
        if len(target_uses) != 1:
            raise ValueError(f'Could not isolate array slot at literal pool address: {item!r}')
        other_uses = [use for use in uses if use not in target_uses]
        if other_uses:
            shared_address_uses.append({'array_pc': item['array_pc'], 'slot': item['slot'], 'literal_address': item['literal_address'], 'uses': uses})
    patched_metadata, string_ids, appended_values = metadata_with_literals(metadata, target_literal_values)
    original_ids = strings
    for item in slots:
        new_id = string_ids[item['target']]
        token = struct.unpack('<I', bytes((1, 0, 0, 160)))[0] | new_id << 1
        if token >> 32 != 2684354561 >> 32:
            raise ValueError(f'New metadata literal token overflows runtime encoding: {item!r}')
        address = item['literal_address']
        old_token = struct.unpack_from('<Q', image, address)[0]
        if decode_text_token(old_token, len(original_ids)) != item['source_id']:
            raise ValueError(f'Memory literal token changed unexpectedly at {address:#x}')
        struct.pack_into('<Q', image, address, token)
        item['target_id'] = new_id
        item['target_token_hex'] = f'{token:016x}'
    rebuilt = rebuild_nso(nso, image)
    if output_root.exists():
        raise FileExistsError(f'Refusing to overwrite existing output: {output_root}')
    output_root.mkdir(parents=True)
    (output_root / 'main').write_bytes(rebuilt)
    (output_root / 'global-metadata.dat').write_bytes(patched_metadata)
    readback_strings = literals(patched_metadata)
    readback_image, readback_arrays, _readback_loads, _readback_accesses = trace_stores(rebuilt, len(readback_strings))
    for item in slots:
        actual_id = item['target_id']
        if readback_strings[actual_id] != item['target']:
            raise ValueError(f'Metadata target literal readback failed: {item!r}')
        trace = readback_arrays[item['array_pc']]['stores'][item['slot']]
        if not trace or any((store['literal_id'] != actual_id for store in trace)):
            raise ValueError(f'Native array slot reference readback failed: {item!r}, {trace!r}')
    report = {'title_id': '010090802801A000', 'source_main_sha256': hashlib.sha256(nso).hexdigest(), 'patched_main_sha256': hashlib.sha256(rebuilt).hexdigest(), 'source_metadata_sha256': hashlib.sha256(metadata).hexdigest(), 'patched_metadata_sha256': hashlib.sha256(patched_metadata).hexdigest(), 'source_build_id': nso[64:96].hex(), 'input_literal_count': len(strings), 'output_literal_count': len(readback_strings), 'new_unique_literals': len(appended_values), 'redirected_slots': len(slots), 'nameplate_slots': sum((item['kind'] == 'dialogue_nameplate' for item in slots)), 'system_prompt_slots': sum((item['kind'] == 'system_prompt' for item in slots)), 'shared_source_literal_ids': sum((len(values) > 1 for values in target_by_id.values())), 'shared_pool_address_conflicts': len(shared_address_uses), 'redirected_fields': slots, 'shared_pool_address_conflicts_detail': shared_address_uses, 'runtime_tested': False, 'verification': 'repacked NSO readback re-traced to the intended new metadata literal IDs and target strings'}
    (output_root / 'redirect_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report

def build(output_root: Path):
    metadata, strings, arrays, nameplates, nonstory = load_inputs()
    nso = MAIN_SOURCE.read_bytes()
    if nso[64:80].hex().lower() != 'aef1fb44a4223fba3cc364199ce3aa67':
        raise ValueError('Unexpected NSO Build ID')
    image, traced_arrays, _literal_loads, base_memory_loads, _memory_accesses = trace_stores(nso, len(strings))
    verify_literal_pool_safety(nso, image)
    original_image = bytes(image)
    slots = target_slots(arrays, nameplates, nonstory)
    target_by_load_pc: dict[int, dict] = {}
    target_literal_values = []
    for item in slots:
        item['store_traces'] = traced_arrays.get(item['array_pc'], {}).get('stores', {}).get(item['slot'], [])
        if not item['store_traces']:
            raise ValueError(f'No native literal store trace: {item!r}')
        current_id = item['store_traces'][0]['literal_id']
        if strings[current_id] != item['source']:
            raise ValueError(f"Traced literal does not match source array text: slot={item['slot']} source={item['source']!r} id={current_id} literal={strings[current_id]!r}")
        item['source_id'] = current_id
        item['target_literal_addresses'] = []
        for trace in item['store_traces']:
            if trace['literal_id'] != current_id:
                raise ValueError(f'Literal trace ID mismatch: {item!r} / {trace!r}')
            if trace['literal_address'] is None or trace['literal_load_pc'] is None:
                raise ValueError(f'Literal trace has no source load address: {item!r}')
            load_pc = trace['literal_load_pc']
            previous = target_by_load_pc.get(load_pc)
            if previous and previous is not item:
                raise ValueError(f'Target fields share one literal load instruction: {load_pc:#x}')
            target_by_load_pc[load_pc] = item
        item['source_literal_addresses'] = sorted({trace['literal_address'] for trace in item['store_traces']})
        item['source_load_pcs'] = sorted({trace['literal_load_pc'] for trace in item['store_traces']})
        target_literal_values.append(item['target'])
    patched_metadata, string_ids, appended_values = metadata_with_literals(metadata, target_literal_values)
    patched_strings = literals(patched_metadata)
    selected_base_definitions: dict[int, dict] = {}
    for item in slots:
        for trace in item['store_traces']:
            definition = trace['literal_base_definition']
            if not definition or definition.get('kind') != 'load':
                raise ValueError(f'Target literal base is not an isolated pointer load: {item!r}')
            base_pc = definition['pc']
            previous = selected_base_definitions.get(base_pc)
            if previous and previous != definition:
                raise ValueError(f'Conflicting base definitions at {base_pc:#x}')
            selected_base_definitions[base_pc] = definition
    action_by_load_pc: dict[int, dict] = {}
    for base_pc in selected_base_definitions:
        base_instruction = struct.unpack_from('<I', image, base_pc)[0]
        if base_instruction & 4290772992 != 4181721088:
            raise ValueError(f'Base definition is not an unsigned 64-bit LDR: {base_pc:#x}')
        for load in base_memory_loads.get(base_pc, []):
            load_pc = load['load_pc']
            instruction = struct.unpack_from('<I', image, load_pc)[0]
            instruction_register = instruction >> 5 & 31
            instruction_offset = (instruction >> 10 & 4095) * 8
            if instruction & 4290772992 != 4181721088:
                raise ValueError(f'Base-pointer consumer is not an unsigned 64-bit LDR: {load_pc:#x}')
            if instruction_register != load['base_register']:
                raise ValueError(f'Literal load base-register mismatch: {load!r}')
            if instruction_offset != load['byte_offset']:
                raise ValueError(f'Literal load offset mismatch: {load!r}')
            if load['address'] < 0 or load['address'] > len(image) - 8:
                raise ValueError(f'Literal load address is out of range: {load!r}')
            if struct.unpack_from('<Q', image, load['address'])[0] != load['raw_value']:
                raise ValueError(f'Literal load value changed during tracing: {load!r}')
            target = target_by_load_pc.get(load_pc)
            if target:
                source_id = decode_text_token(load['raw_value'], len(strings))
                if source_id != target['source_id']:
                    raise ValueError(f'Target literal source ID changed: {target!r} / {load!r}')
                token_id = string_ids[target['target']]
                token = struct.unpack('<I', bytes((1, 0, 0, 160)))[0] | token_id << 1
                if token > 4294967295 or decode_text_token(token, len(patched_strings)) != token_id:
                    raise ValueError(f'Metadata literal token overflows runtime encoding: {target!r}')
                target['target_id'] = token_id
                target['target_token_hex'] = f'{token:016x}'
                target_text = target['target']
                is_target = True
            else:
                token = load['raw_value']
                token_id = decode_text_token(token, len(strings))
                target_text = strings[token_id] if token_id is not None else None
                is_target = False
            action = {**load, 'base_definition_pc': base_pc, 'token_value': token, 'token_id': token_id, 'target_text': target_text, 'is_translated_target': is_target}
            previous = action_by_load_pc.get(load_pc)
            if previous and previous != action:
                raise ValueError(f'Conflicting base-pointer loads at {load_pc:#x}')
            action_by_load_pc[load_pc] = action
    missing_loads = set(target_by_load_pc) - set(action_by_load_pc)
    if missing_loads:
        raise ValueError(f'Target literal loads are missing from base groups: {sorted(missing_loads)!r}')
    ordered_tokens = list(dict.fromkeys((action['token_value'] for _, action in sorted(action_by_load_pc.items()))))
    pool_capacity = (LITERAL_POOL_END - LITERAL_POOL_START) // 8
    if len(ordered_tokens) > pool_capacity:
        raise ValueError(f'Literal token pool is too small: need {len(ordered_tokens)}, have {pool_capacity}')
    token_addresses = {token: LITERAL_POOL_START + index * 8 for index, token in enumerate(ordered_tokens)}
    literal_pool_page = LITERAL_POOL_START & ~4095
    if any((address & ~4095 != literal_pool_page for address in token_addresses.values())):
        raise ValueError('Unique token values do not fit within one ADRP page')
    patch_ranges = []
    for token, address in token_addresses.items():
        struct.pack_into('<Q', image, address, token)
        patch_ranges.append((address, address + 8))
    for base_pc in selected_base_definitions:
        base_instruction = struct.unpack_from('<I', image, base_pc)[0]
        register = base_instruction & 31
        replacement = encode_adrp(base_pc, literal_pool_page, register)
        struct.pack_into('<I', image, base_pc, replacement)
        patch_ranges.append((base_pc, base_pc + 4))
    for load_pc, action in action_by_load_pc.items():
        instruction = struct.unpack_from('<I', image, load_pc)[0]
        address = token_addresses[action['token_value']]
        byte_offset = address - literal_pool_page
        replacement = encode_ldr_offset(instruction, byte_offset)
        struct.pack_into('<I', image, load_pc, replacement)
        action['target_literal_address'] = address
        action['target_load_offset'] = byte_offset
        patch_ranges.append((load_pc, load_pc + 4))
        if action['is_translated_target']:
            target_by_load_pc[load_pc]['target_literal_addresses'].append(address)
    merged_patch_ranges = []
    for range_start, range_end in sorted(patch_ranges):
        if merged_patch_ranges and range_start <= merged_patch_ranges[-1][1]:
            merged_patch_ranges[-1] = (merged_patch_ranges[-1][0], max(merged_patch_ranges[-1][1], range_end))
        else:
            merged_patch_ranges.append((range_start, range_end))
    last_checked = 0
    for range_start, range_end in merged_patch_ranges:
        if original_image[last_checked:range_start] != image[last_checked:range_start]:
            raise ValueError(f'Unexpected memory change before patch range {range_start:#x}')
        last_checked = range_end
    if original_image[last_checked:] != image[last_checked:]:
        raise ValueError('Unexpected memory change after final patch range')
    rebuilt = rebuild_nso(nso, image)
    readback_strings = literals(patched_metadata)
    readback_image, readback_arrays, _readback_literals, readback_base_loads, _readback_accesses = trace_stores(rebuilt, len(readback_strings))
    readback_loads_by_pc = {}
    for base_pc, loads in readback_base_loads.items():
        for load in loads:
            previous = readback_loads_by_pc.get(load['load_pc'])
            current = (load['address'], load['raw_value'], base_pc)
            if previous and previous != current:
                raise ValueError(f'Readback load PC has conflicting addresses: {load!r}')
            readback_loads_by_pc[load['load_pc']] = current
    for load_pc, action in action_by_load_pc.items():
        actual = readback_loads_by_pc.get(load_pc)
        expected_address = action['target_literal_address']
        if not actual or actual[0] != expected_address:
            raise ValueError(f'Literal load did not redirect: {action!r}, actual={actual!r}')
        if actual[1] != action['token_value']:
            raise ValueError(f'Literal load value failed readback: {action!r}, actual={actual!r}')
        if action['token_id'] is not None:
            if decode_text_token(actual[1], len(readback_strings)) != action['token_id']:
                raise ValueError(f'Literal token ID failed readback: {action!r}')
            if readback_strings[action['token_id']] != action['target_text']:
                raise ValueError(f'Literal token text failed readback: {action!r}')
    for item in slots:
        actual_id = item['target_id']
        if readback_strings[actual_id] != item['target']:
            raise ValueError(f'Metadata target literal readback failed: {item!r}')
        trace = readback_arrays[item['array_pc']]['stores'][item['slot']]
        if not trace or any((store['literal_id'] != actual_id for store in trace)):
            raise ValueError(f'Native array slot reference readback failed: {item!r}, {trace!r}')
    expected_arrays = {array['pc']: dict(array['values']) for array in arrays}
    for item in slots:
        expected_arrays[item['array_pc']][str(item['slot'])] = item['target']
    for array_pc, expected_values in expected_arrays.items():
        actual_stores = readback_arrays.get(array_pc, {}).get('stores', {})
        actual_values = {}
        for slot, traces in actual_stores.items():
            literal_ids = {trace['literal_id'] for trace in traces}
            if len(literal_ids) != 1:
                raise ValueError(f'Readback array slot has conflicting literal IDs: {array_pc:#x}/{slot}')
            actual_values[str(slot)] = readback_strings[next(iter(literal_ids))]
        if actual_values != expected_values:
            raise ValueError(f'Native array readback differs at {array_pc:#x}: expected={len(expected_values)} slots, actual={len(actual_values)}')
    if output_root.exists():
        raise FileExistsError(f'Refusing to overwrite existing output: {output_root}')
    output_root.mkdir(parents=True)
    (output_root / 'main').write_bytes(rebuilt)
    (output_root / 'global-metadata.dat').write_bytes(patched_metadata)
    preserved_loads = sum((not action['is_translated_target'] for action in action_by_load_pc.values()))
    source_literal_counts = defaultdict(int)
    for item in slots:
        source_literal_counts[item['source_id']] += 1
    report = {'title_id': '010090802801A000', 'source_main_sha256': hashlib.sha256(nso).hexdigest(), 'patched_main_sha256': hashlib.sha256(rebuilt).hexdigest(), 'source_metadata_sha256': hashlib.sha256(metadata).hexdigest(), 'patched_metadata_sha256': hashlib.sha256(patched_metadata).hexdigest(), 'source_build_id': nso[64:96].hex(), 'input_literal_count': len(strings), 'output_literal_count': len(readback_strings), 'new_unique_literals': len(appended_values), 'redirected_slots': len(slots), 'nameplate_slots': sum((item['kind'] == 'dialogue_nameplate' for item in slots)), 'system_prompt_slots': sum((item['kind'] == 'system_prompt' for item in slots)), 'unique_nameplate_translation_keys': len(nameplates['translations']), 'redirected_base_definitions': len(selected_base_definitions), 'redirected_qword_loads': len(action_by_load_pc), 'preserved_non_target_qword_loads': preserved_loads, 'shared_source_literal_ids': sum((count > 1 for count in source_literal_counts.values())), 'literal_token_pool': {'start': LITERAL_POOL_START, 'end_exclusive': LITERAL_POOL_END, 'capacity_qwords': pool_capacity, 'used_unique_qwords': len(token_addresses), 'unused_qwords': pool_capacity - len(token_addresses), 'page': literal_pool_page}, 'redirected_fields': slots, 'redirected_qword_load_details': list(action_by_load_pc.values()), 'runtime_tested': False, 'verification': 'repacked NSO readback re-traced each redirected qword load, all intended target slots, all non-target native array strings, and unchanged memory outside explicit patch ranges'}
    (output_root / 'redirect_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=OUTPUT_ROOT)
    args = parser.parse_args()
    result = build(args.output)
    print(json.dumps({key: value for key, value in result.items() if key not in ('redirected_fields', 'redirected_qword_load_details')}, ensure_ascii=False, indent=2))
