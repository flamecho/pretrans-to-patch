"""Source-only coverage leads beyond the historical story-only extractor."""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(_ptp_config.value('input_0bc12f2fb7'))))
sys.path.insert(0, str(WORK / 'adapters'))
from audit_sorayume import sora, archive

def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    resource = WORK / 'resources'
    entries, data = archive.load(resource / 'SCRDATA.BIN', resource / 'SCRDATA.ARC')
    all_texts, all_operands, nameplates = ([], [], defaultdict(list))
    stats = Counter()
    for entry in entries:
        code = archive.unpack_entry(data, entry)
        rows, error = sora.D.disasm(code)
        assert error is None or not error
        stats['scripts'] += 1
        for offset, op, size, identity, operands in rows:
            for operand_index, (kind, text) in enumerate(operands):
                if kind != 3:
                    continue
                record = {'script': entry['name'], 'offset': offset, 'id': identity, 'opcode': op, 'operand': operand_index, 'source': text, 'native_size': size}
                all_operands.append(record)
                if op in {90, 252, 240, 92}:
                    all_texts.append(record)
                if op == 253 and any((t == 6 and value == '2402' for t, value in operands)):
                    nameplates[text].append({k: record[k] for k in ('script', 'offset', 'id')})
                stats[f'strings_op_{op:04x}'] += 1
    native = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    _, ro_offset, ro_size = struct.unpack_from('<III', nso, 32)
    ro_end = ro_offset + ro_size
    native_candidates = []
    for match in re.finditer(b'[^\\0]{3,1024}\\0', native[ro_offset:ro_end]):
        raw = match[0][:-1]
        for encoding in ['utf-8', 'cp932']:
            try:
                text = raw.decode(encoding)
            except UnicodeError:
                continue
            if not re.search('[ぁ-ヿ一-鿿]', text) or sum((c.isprintable() or c in '\n\r\t' for c in text)) < len(text) * 0.98:
                continue
            native_candidates.append({'offset': ro_offset + match.start(), 'encoding': encoding, 'source': text, 'classification': 'candidate_not_yet_proven_visible'})
            break
    dump(WORK / 'all_script_string_operands.json', all_operands)
    dump(WORK / 'all_message_choice_title_operands.json', all_texts)
    dump(WORK / 'speaker_nameplate_inventory.json', [{'source': key, 'count': len(value), 'selectors': value} for key, value in nameplates.items()])
    dump(WORK / 'native_ui_candidate_strings.json', native_candidates)
    database = Path(_ptp_config.value('input_e75750118a'))
    with zipfile.ZipFile(database) as z:
        db_members = [{'name': i.filename, 'bytes': i.file_size, 'encrypted': bool(i.flag_bits & 1), 'crc32': i.CRC} for i in z.infolist()]
    summary = {'source': str(Path(_ptp_config.value('input_6eff61fe42'))), 'user_directory_resolved_to_same_name_xci': True, 'title_id': '0100E6A027760000', 'source_version': 0, 'required_visible_scope': 'all non-image visible text, including native system UI, choices, names, name entry and extras', 'historical_story_extractor_exclusions_not_current_scope_exclusions': True, 'all_script_string_operands': len(all_operands), 'raw_message_choice_title_operands_including_debug': len(all_texts), 'nameplate_unique_values': len(nameplates), 'nameplate_assignments': sum(map(len, nameplates.values())), 'native_rodata_extent': [ro_offset, ro_end], 'native_ui_candidates': len(native_candidates), 'native_candidates_are_not_a_visibility_or_coverage_claim': True, 'database': str(database), 'database_sha256': hashlib.sha256(database.read_bytes()).hexdigest(), 'database_members': db_members, 'translation_provenance': 'User-supplied database, prefer machineTrans.rengong; field name alone does not prove human proofreading.', 'story_match_report': str(WORK / 'translation_audit.json'), 'pending': ['native UI consumer classification and translation', 'all nameplate/default-name sources', 'renderer width/scale and halfwidth/fullwidth behavior', 'font preview approval', 'translation context review', 'semantic soft-break plan and inverse proof'], 'runtime_tested': False, 'patch_produced': False, 'font_approval': 'WAITING_USER'}
    dump(WORK / 'scope_inventory_summary.json', summary)
    print(json.dumps({k: summary[k] for k in ['all_script_string_operands', 'raw_message_choice_title_operands_including_debug', 'nameplate_unique_values', 'nameplate_assignments', 'native_ui_candidates', 'font_approval']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
