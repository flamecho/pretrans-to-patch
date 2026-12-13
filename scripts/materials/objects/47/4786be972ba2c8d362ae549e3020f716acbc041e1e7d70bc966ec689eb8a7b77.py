"""Bounded native-entry evidence; does not modify DLLs, modules or installation."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
OUT = Path(__file__).resolve().parent
WORK = OUT.parent
sys.path[:0] = [str(WORK), str(WORK / 'diagnostic_deps')]
from project import log
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    source = WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf'
    native = source.read_bytes()
    assert sha(native) == '6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715'
    managed = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8-sig'))
    methods = {m['token']: m for t in managed for m in t['methods']}
    defaults = [r for r in plan if r.get('source_op', 'ldstr') != 'ldstr']
    selected = [m for m in methods.values() if m['signature'] in ['System.Void Objects.TextLetter::SetWidth(System.Int32)', 'System.Single mv_PspDef.PspDef::GetCharacterAreaWidth2(System.Single)']]
    selected += [methods[r['method_token']] for r in defaults]
    selected += [m for m in methods.values() if m['name'] == 'SetHistoryParts' and 'Scenes.HistoryScene::' in m['signature']]
    assert struct.unpack_from('<I', native, 28819600)[0] == 2164618832
    methods_file = 358192
    code_offsets_file = 8415632
    assert struct.unpack_from('<I', native, code_offsets_file)[0] == 16
    disassembler = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    rows = []
    text = []
    for method in selected:
        index = (method['token'] & 16777215) - 1
        start_delta, end_delta = struct.unpack_from('<II', native, code_offsets_file + index * 4)
        start, end = (methods_file + start_delta, methods_file + end_delta)
        assert 0 <= start < end <= 28740936
        va = 2164260864 + start - 224
        code = native[start:end]
        instructions = [{'va': f'0x{i.address:08x}', 'file_offset': i.address - va + start, 'bytes': i.bytes.hex(), 'mnemonic': i.mnemonic, 'operands': i.op_str} for i in disassembler.disasm(code, va)]
        row = {'token': f"0x{method['token']:08x}", 'signature': method['signature'], 'file_offset': start, 'original_va': f'0x{va:08x}', 'runtime_dump_va': f'0x{va + 18395136:08x}', 'bytes': end - start, 'sha256': sha(code), 'managed_instructions': method['instructions'], 'native_instructions': instructions}
        rows.append(row)
        text.append(f"\n{row['token']} {method['signature']}\nfile=0x{start:x} originalVA={row['original_va']} size={len(code)}")
        text += [f"{i['va']}  {i['bytes']:10s}  {i['mnemonic']} {i['operands']}" for i in instructions]
    report = {'source': str(source), 'source_sha256': sha(native), 'methods_symbol_original_va': '0x81057650', 'methods_symbol_file_offset': methods_file, 'methods_symbol_runtime_va': '0x821e2650', 'code_offsets_table_file_offset': code_offsets_file, 'important_rule': 'code_offsets are relative to the Assembly-CSharp methods symbol, not to PT_LOAD.vaddr.', 'entries': rows, 'default_name_plan': defaults, 'width_evidence': {'method': 'Objects.TextLetter.SetWidth', 'char_draw_width_store_original_va': '0x813961dc', 'char_draw_width_field_offset': 52, 'char_area_width_store_original_va': '0x8139624c', 'char_area_width_field_offset': 60, 'inlined_formula': '(width - width / 5.0) * 2.0', 'important': 'Native SetWidth inlines the width formula; patching only GetCharacterAreaWidth2 would not affect this consumer.', 'required_future_work': 'A per-character native solution must read the actual character and final Font advance. Do not replace this with one global scale.'}, 'default_name_evidence': {'row_value_il_offset': 61, 'dc_empty_field_load_native_va': '0x81493610', 'dc_empty_value_load_native_va': '0x81493614', 'future_work': 'Only the first row value of each keyvalue cctor may change. Reuse/allocate a real string GOT reference and adjust method initialization metadata as required; never overwrite String.Empty globally.'}, 'history_evidence': {'comparator_il_offset': 61, 'comparator_original_va': '0x813d5fec', 'comparator_target_original_va': '0x817f3460', 'name_from_table_register': 'r0', 'name_from_log_register': 'r1', 'future_work': 'Translate or normalize only the history lookup input, preserving displayed log name and resource-key consumers. No proof yet that globally changing Sqt character names is safe.'}, 'runtime_tested': False, 'native_module_modified': False, 'candidate_built': False, 'installed': False}
    (OUT / 'native_helper_entries.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    (OUT / 'native_helper_disassembly.txt').write_text('\n'.join(text) + '\n', 'utf-8')
    (OUT / 'README.md').write_text(_ptp_config.value('text_data_658f56e9dd'), 'utf-8')
    log(_ptp_config.value('text_data_207a474ccb'))
    print(json.dumps({'entries': len(rows), 'report': str(OUT / 'native_helper_entries.json'), 'native_modified': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
