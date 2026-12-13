from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(Path(_ptp_config.value('input_31c602cd74'))))
import redirect_static_native_literals as native
SOURCE_METADATA = ROOT / 'stage_complete_eden_2026-12-03_v0.3.4_from_v0.3.0' / 'payload' / 'romfs' / 'Data' / 'Managed' / 'Metadata' / 'global-metadata.dat'
SOURCE_MAIN = ROOT / 'reports' / 'extraction_reaudit' / 'main'
SELECTOR_REPORT = ROOT / 'stage_static_native_context_2026-12-02_v5_nameplates' / 'redirect_report.json'
OUTPUT_ROOT = ROOT / 'stage_nameplate_romfs_only_2026-12-03_v1'
OUTPUT_METADATA = OUTPUT_ROOT / 'romfs' / 'Data' / 'Managed' / 'Metadata' / 'global-metadata.dat'
OUTPUT_REPORT = ROOT / 'reports' / 'nameplate_romfs_only_2026-12-03_v1.json'
NAMEPLATE_KINDS = {'dialogue_nameplate', 'dialogue_nameplate_supplement'}
TRANSLATED_KINDS = NAMEPLATE_KINDS | {'default_name_initialization'}
TOKEN_RE = re.compile('\\{[^{}]+\\}|<[^<>]+>')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def replace_existing_literal_ids(metadata: bytes, replacement_by_id: dict[int, str]) -> tuple[bytes, dict]:
    """Rewrite selected UTF-8 literal values while retaining every literal ID."""
    header = struct.unpack_from('<11I', metadata)
    table_offset, table_size, table_count, data_offset, data_size, entry_count = header[2:8]
    if table_size != table_count * 4 or table_count != entry_count + 1:
        raise ValueError('Unexpected IL2CPP string-literal table header.')
    if data_offset + data_size != len(metadata):
        raise ValueError('The active literal heap is not at EOF; refusing an in-place rewrite.')
    offsets = list(struct.unpack_from(f'<{table_count}I', metadata, table_offset))
    if offsets[0] != 0 or offsets[-1] != data_size:
        raise ValueError('The active literal offsets do not span the declared heap.')
    old_heap = metadata[data_offset:data_offset + data_size]
    original_literals = native.literals(metadata)
    rebuilt_heap = bytearray()
    rebuilt_offsets = [0]
    for literal_id, (start, end) in enumerate(zip(offsets, offsets[1:])):
        original = old_heap[start:end].decode('utf-8')
        value = replacement_by_id.get(literal_id, original)
        rebuilt_heap.extend(value.encode('utf-8'))
        rebuilt_offsets.append(len(rebuilt_heap))
    if len(rebuilt_heap) > data_size:
        raise ValueError('Translations exceed the existing RomFS literal heap; no output written.')
    output = bytearray(metadata)
    table_bytes = struct.pack(f'<{len(rebuilt_offsets)}I', *rebuilt_offsets)
    if len(table_bytes) != table_size:
        raise ValueError('Rebuilt literal-offset table changed size.')
    output[table_offset:table_offset + table_size] = table_bytes
    output[data_offset:data_offset + len(rebuilt_heap)] = rebuilt_heap
    struct.pack_into('<I', output, 24, len(rebuilt_heap))
    del output[data_offset + len(rebuilt_heap):]
    rebuilt = bytes(output)
    readback = native.literals(rebuilt)
    if len(readback) != entry_count:
        raise ValueError('Literal count changed during asset rewrite.')
    for literal_id, target in replacement_by_id.items():
        if readback[literal_id] != target:
            raise ValueError(f'Literal {literal_id} failed target readback.')
    unchanged = all((readback[literal_id] == original_literals[literal_id] for literal_id in range(entry_count) if literal_id not in replacement_by_id))
    if not unchanged:
        raise ValueError('A non-target literal changed during asset rewrite.')
    return (rebuilt, {'literal_count': entry_count, 'old_heap_size': data_size, 'new_heap_size': len(rebuilt_heap), 'metadata_size_delta': len(rebuilt) - len(metadata), 'non_target_literals_unchanged': unchanged})

def main() -> None:
    if OUTPUT_ROOT.exists() or OUTPUT_REPORT.exists():
        raise FileExistsError('Refusing to overwrite an existing nameplate asset-only candidate.')
    for path in (SOURCE_METADATA, SOURCE_MAIN, SELECTOR_REPORT):
        if not path.is_file():
            raise FileNotFoundError(path)
    source_metadata = SOURCE_METADATA.read_bytes()
    source_literals = native.literals(source_metadata)
    report = json.loads(SELECTOR_REPORT.read_text(encoding='utf-8'))
    selectors = [row for row in report['target_selectors'] if row['kind'] in TRANSLATED_KINDS]
    nameplate_selectors = [row for row in selectors if row['kind'] in NAMEPLATE_KINDS]
    default_name_selectors = [row for row in selectors if row['kind'] == 'default_name_initialization']
    if len(nameplate_selectors) != 264:
        raise ValueError(f'Expected 264 nameplate selectors, found {len(nameplate_selectors)}.')
    if len(default_name_selectors) != 1:
        raise ValueError(f'Expected one default-name initializer, found {len(default_name_selectors)}.')
    replacement_by_id: dict[int, str] = {}
    rows_by_id: dict[int, list[dict]] = {}
    for row in selectors:
        literal_id = int(row['source_id'])
        source = row['source']
        target = row['target']
        if literal_id >= len(source_literals):
            raise ValueError(f"Source literal mismatch for native selector {row['array_pc']:#x}/{row['slot']} (ID {literal_id}).")
        current = source_literals[literal_id]
        if current not in {source, target}:
            raise ValueError(f"Unexpected current value for native selector {row['array_pc']:#x}/{row['slot']} (ID {literal_id}).")
        if Counter(TOKEN_RE.findall(source)) != Counter(TOKEN_RE.findall(target)):
            raise ValueError(f"Dynamic token mismatch for native selector {row['array_pc']:#x}/{row['slot']}.")
        previous = replacement_by_id.setdefault(literal_id, target)
        if previous != target:
            raise ValueError(f'Literal ID {literal_id} has conflicting translations.')
        rows_by_id.setdefault(literal_id, []).append(row)
    _, native_arrays, *_ = native.trace_stores(SOURCE_MAIN.read_bytes(), len(source_literals))
    for row in selectors:
        array_pc = int(row['array_pc'])
        slot = int(row['slot'])
        traces = native_arrays.get(array_pc, {}).get('stores', {}).get(slot, [])
        ids = {int(trace['literal_id']) for trace in traces}
        if ids != {int(row['source_id'])}:
            raise ValueError(f'Original main does not resolve selector {array_pc:#x}/{slot} to its audited source ID.')
    candidate, heap_report = replace_existing_literal_ids(source_metadata, replacement_by_id)
    candidate_literals = native.literals(candidate)
    if candidate_literals == source_literals:
        raise ValueError('The asset rewrite produced no literal changes.')
    voice_shared_ids = sorted((literal_id for literal_id, rows in rows_by_id.items() if any((row['kind'] == 'voice_setting' for row in report['target_selectors'] if int(row['source_id']) == literal_id))))
    OUTPUT_METADATA.parent.mkdir(parents=True, exist_ok=False)
    OUTPUT_METADATA.write_bytes(candidate)
    if OUTPUT_METADATA.read_bytes() != candidate:
        raise ValueError('Written RomFS candidate failed byte-for-byte readback.')
    audit = {'status': 'PASS', 'date': '2026-12-03', 'candidate_type': 'RomFS metadata-only nameplate/default-name overlay', 'runtime_tested': False, 'source_metadata': {'path': str(SOURCE_METADATA), 'size': len(source_metadata), 'sha256': sha256(source_metadata)}, 'output_metadata': {'path': str(OUTPUT_METADATA), 'romfs_relative_path': 'Data/Managed/Metadata/global-metadata.dat', 'size': len(candidate), 'sha256': sha256(candidate)}, 'patch_scope': {'romfs_file_count': 1, 'ips_included': False, 'main_modified': False, 'nameplate_selectors': len(nameplate_selectors), 'default_name_initializers': len(default_name_selectors), 'unique_literal_ids_rewritten': len(replacement_by_id), 'name_literals_also_used_by_voice_settings': len(voice_shared_ids)}, 'heap_rewrite': heap_report, 'literal_replacements': [{'literal_id': literal_id, 'source': source_literals[literal_id], 'target': replacement_by_id[literal_id], 'selector_count': len(rows_by_id[literal_id])} for literal_id in sorted(replacement_by_id)], 'checks': {'source_literal_matches_all_audited_selectors': True, 'dynamic_tokens_preserved': True, 'original_main_selects_existing_literal_ids': True, 'literal_count_preserved': True, 'non_target_literals_unchanged': True, 'romfs_only_no_ips': True, 'runtime_tested': False}}
    OUTPUT_REPORT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': audit['status'], 'output': str(OUTPUT_METADATA), 'metadata_size': len(candidate), 'metadata_sha256': sha256(candidate), 'nameplate_selectors': len(nameplate_selectors), 'default_name_initializers': len(default_name_selectors), 'unique_literal_ids_rewritten': len(replacement_by_id), 'voice_setting_names_shared': len(voice_shared_ids), 'ips_included': False, 'runtime_tested': False}, ensure_ascii=True))
if __name__ == '__main__':
    main()
