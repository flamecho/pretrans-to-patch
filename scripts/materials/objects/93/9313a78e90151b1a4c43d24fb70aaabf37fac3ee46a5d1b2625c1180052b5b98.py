"""Independent native CPU checks for the v6 packed backup repair.

The game is never started. Windows calls are modeled by the retained analyzer.
"""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import pefile
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
sys.path.insert(0, _ptp_config.value('input_6f19e03715'))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_INVALID
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX, UC_X86_REG_EIP
from build_resource_backup_v6 import STAGE as CANDIDATE, LEAVES, BACKUP, BACKUP_SIZE, changed_spans
from trace_backup_layers import replace_once
STAGE = WORK / 'cpu-resource-backup-v6'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def native_depack():
    STAGE.mkdir(exist_ok=True)
    data = (CANDIDATE / 'grimmDC.exe').read_bytes()
    pe = pefile.PE(data=data)
    model = Uc(UC_ARCH_X86, UC_MODE_32)
    model.mem_map(4194304, 33554432)
    model.mem_write(4194304, data[:pe.OPTIONAL_HEADER.SizeOfHeaders])
    for section in pe.sections:
        model.mem_write(4194304 + section.VirtualAddress, section.get_data())
    code = (WORK / 'decrypted-first-stage.bin').read_bytes()
    model.mem_write(21483520, code)
    model.mem_map(50331648, 1048576)
    stop, stack = (36700160, 51376128)
    model.mem_write(stack, struct.pack('<3I', stop, 21484024, 17887252))
    model.reg_write(UC_X86_REG_ESP, stack)
    invalid = []

    def reject_api(machine, access, address, size, value, context):
        invalid.append({'pc': hex(machine.reg_read(UC_X86_REG_EIP)), 'address': hex(address)})
        return False
    model.hook_add(UC_HOOK_MEM_INVALID, reject_api)
    model.emu_start(21483685, stop, timeout=30000000, count=150000000)
    assert model.reg_read(UC_X86_REG_EIP) == stop and (not invalid)
    length = model.reg_read(UC_X86_REG_EAX)
    actual = bytes(model.mem_read(17887252, length))
    desired = (CANDIDATE / 'modified-stage.bin').read_bytes()
    assert actual == desired
    (STAGE / 'native-decoded-stage.bin').write_bytes(actual)
    result = {'entry': '0x147d0a5', 'output_bytes': length, 'output_sha256': sha(actual), 'expected_byte_exact': True, 'invalid_accesses': invalid, 'game_launched': False, 'host_api_calls_forwarded': False, 'runtime_tested': False, 'candidate_sha256': sha(data)}
    save(STAGE / 'native-depacker.json', result)
    print(json.dumps(result, indent=2), flush=True)

def replay():
    STAGE.mkdir(exist_ok=True)
    depack = json.loads((STAGE / 'native-depacker.json').read_text(encoding='utf-8'))
    assert depack['candidate_sha256'] == sha((CANDIDATE / 'grimmDC.exe').read_bytes())
    path = WORK / 'cpu_unpack_analysis.py'
    source = path.read_text(encoding='utf-8')
    source = replace_once(source, "checkpoint = WORK / 'cpu-analysis-checkpoint-native-exports-v4.pkl.gz'", "checkpoint = STAGE / 'replay-checkpoint.pkl.gz'")
    source = replace_once(source, "checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'", "checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-replay-v5' / '__fresh_no_checkpoint__.pkl.gz'")
    source = replace_once(source, "        for begin, length, permissions, raw in restored['memory']:\n            uc.mem_map(begin, length, permissions)\n            uc.mem_write(begin, raw)", "        restore_regions = restored['memory']\n        restore_coalesced = (STAGE / 'replay.json').exists() and any(\n            event['stage'] == 'after_native_restore'\n            for event in json.loads((STAGE / 'replay.json').read_text(encoding='utf-8')).get('resource_events', []))\n        if restore_coalesced:\n            # Merge only immediately adjacent, equally permitted CPU mappings.\n            # No hole is mapped and no byte or permission changes. Query APIs\n            # whose modeled result depends on the split are rejected below.\n            merged = []\n            for begin, length, permissions, raw in restore_regions:\n                if merged and merged[-1][0] + merged[-1][1] == begin and merged[-1][2] == permissions:\n                    merged[-1][1] += length\n                    merged[-1][3].extend(raw)\n                else:\n                    merged.append([begin, length, permissions, bytearray(raw)])\n            restore_regions = merged\n        print('Restoring isolated CPU memory regions:', len(restore_regions), flush=True)\n        for begin, length, permissions, raw in restore_regions:\n            uc.mem_map(begin, length, permissions)\n            uc.mem_write(begin, bytes(raw))")
    source = replace_once(source, "            if symbol == 'GetProcAddress':", "            if restore_coalesced and symbol in ('VirtualQuery', 'IsBadReadPtr', 'IsBadWritePtr', 'IsBadCodePtr'):\n                failures.append({'coalesced_model_memory_query_rejected': symbol})\n                uc.emu_stop()\n                return\n            if symbol == 'GetProcAddress':")
    source = replace_once(source, '        if checkpoint_input != checkpoint:\n            for module_name, base in modules.items():', '        if checkpoint_input != checkpoint and checkpoint_start == 0x113580d:\n            for module_name, base in modules.items():')
    source = replace_once(source, '                for page in range(begin, end, 0x1000):\n                    if not any(b <= page <= e for b, e, perm in uc.mem_regions()):', '                # Each page is unique in this request. Reuse one region snapshot\n                # instead of repeatedly materializing thousands of identical entries.\n                mapped_before = list(uc.mem_regions())\n                for page in range(begin, end, 0x1000):\n                    if not any(b <= page <= e for b, e, perm in mapped_before):')
    injection = "    evidence_path = STAGE / 'replay.json'\n    evidence = (json.loads(evidence_path.read_text(encoding='utf-8')).get('resource_events', [])\n                if evidence_path.exists() else [])\n    if checkpoint_input != checkpoint:\n        original_stage = (WORK / 'unpacked-stage-two.bin').read_bytes()\n        decoded_stage = (STAGE / 'native-decoded-stage.bin').read_bytes()\n        for lower, upper in changed_spans(original_stage, decoded_stage, 0x110f014):\n            offset = lower - 0x110f014\n            assert bytes(uc.mem_read(lower, upper-lower)) == original_stage[offset:offset+upper-lower]\n            uc.mem_write(lower, decoded_stage[offset:offset+upper-lower])\n        # This checkpoint already contains the previous overlay. Check all new\n        # payload sections against the exact candidate, without rewriting them.\n        candidate_pe = pefile.PE(data=(CANDIDATE / 'grimmDC.exe').read_bytes())\n        for section in candidate_pe.sections:\n            if section.Name.rstrip(bytes(1)) in (b'.zhtext', b'.fntdata', b'.fntcode'):\n                assert bytes(uc.mem_read(0x400000 + section.VirtualAddress, section.SizeOfRawData)) == section.get_data()\n    if (0x10000000 <= checkpoint_start < 0x1055a000\n            and read32(0x30fdf08) == 0x1185b9f\n            and [read32(0x30fdf0c + 4*i) for i in range(3)] == [0x10000000, 1, 0]):\n        uc.reg_write(UC_X86_REG_ESP, 0x30fdf18)\n        uc.reg_write(UC_X86_REG_EBP, 0x30fdf3c)\n        uc.reg_write(UC_X86_REG_EAX, 1)\n        uc.mem_write(0, struct.pack('<I', 0x30fdff8))\n        checkpoint_start = 0x1185b9f\n        uc.reg_write(UC_X86_REG_EIP, checkpoint_start)\n        call_log.append({'model_action': 'External DLL initializer return at verified boundary',\n                         'source_modified': False, 'runtime_validation': False})\n    if checkpoint_start == 0x112aeca and read32(uc.reg_read(UC_X86_REG_EDI) + 0x80) != 0:\n        uc.mem_write(uc.reg_read(UC_X86_REG_EDI) + 0x80, bytes(4))\n    def check_leaves(machine, origin):\n        result = []\n        for name, relative, rva, length in LEAVES:\n            actual = struct.unpack('<II', machine.mem_read(origin + relative, 8))\n            assert actual == (rva, length), (name, actual, rva, length)\n            result.append({'resource': name, 'rva': rva, 'bytes': length,\n                           'sha256': hashlib.sha256(machine.mem_read(0x400000+rva, length)).hexdigest()})\n        return result\n    def resource_boundary(machine, address, size, context):\n        if address == 0x1456e12:\n            assert bytes(machine.mem_read(address, 6)) == bytes.fromhex('8bbd0d10580a')\n            evidence.append({'stage': 'before_native_restore', 'leaves': check_leaves(machine, BACKUP),\n                             'backup_sha256': hashlib.sha256(machine.mem_read(BACKUP, BACKUP_SIZE)).hexdigest()})\n        elif address == 0x1456e3a:\n            directory = read32(0x400000 + read32(0x40003c) + 0x88) + 0x400000\n            assert bytes(machine.mem_read(directory, BACKUP_SIZE)) == bytes(machine.mem_read(BACKUP, BACKUP_SIZE))\n            evidence.append({'stage': 'after_native_restore', 'leaves': check_leaves(machine, directory),\n                             'resource_directory_va': hex(directory), 'copy_byte_exact': True})\n        elif address == 0x53bbf4:\n            directory = read32(0x400000 + read32(0x40003c) + 0x88) + 0x400000\n            evidence.append({'stage': 'native_entry', 'leaves': check_leaves(machine, directory)})\n            failures.append({'native_entry_reached': hex(address)})\n            machine.emu_stop()\n    uc.hook_add(UC_HOOK_CODE, resource_boundary, begin=0x1456e12, end=0x1456e12)\n    uc.hook_add(UC_HOOK_CODE, resource_boundary, begin=0x1456e3a, end=0x1456e3a)\n    uc.hook_add(UC_HOOK_CODE, resource_boundary, begin=0x53bbf4, end=0x53bbf4)\n"
    source = replace_once(source, '    if not threads:\n', injection + '    if not threads:\n')
    source = replace_once(source, 'count=10_000_000)', 'count=1_000_000)')
    source = replace_once(source, "    (WORK / 'static-image-progress.bin').write_bytes", "    (STAGE / 'static-image-progress.bin').write_bytes")
    source = replace_once(source, "    save(REPORT / 'cpu-resource-unpack-progress.json', result)", "    if result['last_pc'] == '0x53bbf4' and not any(event['stage'] == 'native_entry' for event in evidence):\n        # The retained analyzer's block hook stops before the code hook at OEP.\n        # Verify the stopped CPU state's directory without executing the OEP.\n        directory = read32(0x400000 + read32(0x40003c) + 0x88) + 0x400000\n        evidence.append({'stage': 'native_entry', 'leaves': check_leaves(uc, directory),\n                         'stop_before_native_entry_execution': True})\n    result['resource_events'] = evidence\n    result['adjacent_equal_permission_model_regions_coalesced'] = restore_coalesced\n    save(STAGE / 'replay.json', result)")
    source = replace_once(source, "    print(json.dumps({key: value for key, value in result.items() if key not in ('modeled_api_calls', 'cpu_contexts')}, ensure_ascii=False, indent=2))", "    print(json.dumps({'last_pc': result['last_pc'], 'stopping_conditions': failures, 'resource_event_stages': [row['stage'] for row in evidence]}, indent=2), flush=True)")
    namespace = {'__file__': str(path), '__name__': '__isolated_v6_replay__', 'STAGE': STAGE, 'CANDIDATE': CANDIDATE, 'changed_spans': changed_spans, 'LEAVES': LEAVES, 'BACKUP': BACKUP, 'BACKUP_SIZE': BACKUP_SIZE, 'pefile': pefile, 'UC_HOOK_CODE': UC_HOOK_CODE}
    exec(compile(source, str(path), 'exec'), namespace)
    sys.argv.append('--until-native-code')
    namespace['main']()
if __name__ == '__main__':
    if '--depack' in sys.argv:
        native_depack()
    elif '--replay' in sys.argv:
        replay()
    else:
        raise SystemExit('Use --depack or --replay')
