"""Trace resource restoration in the existing isolated x86 model only.

Never launches the game or forwards a modeled API to the host.
All new outputs stay in this task's dedicated analysis directory.
"""
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
STAGE = WORK / 'cpu-resource-origin-trace-v2'

def replace_once(source, old, new):
    assert source.count(old) == 1, (old[:90], source.count(old))
    return source.replace(old, new)

def main():
    STAGE.mkdir(exist_ok=True)
    path = WORK / 'cpu_unpack_analysis.py'
    source = path.read_text(encoding='utf-8')
    source = replace_once(source, "checkpoint = WORK / 'cpu-analysis-checkpoint-native-exports-v4.pkl.gz'", "checkpoint = STAGE / 'trace-checkpoint.pkl.gz'")
    source = replace_once(source, "checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'", "checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-replay-v5' / '__fresh_no_checkpoint__.pkl.gz'")
    source = replace_once(source, '        if checkpoint_input != checkpoint:\n            for module_name, base in modules.items():', '        if checkpoint_input != checkpoint and checkpoint_start == 0x113580d:\n            for module_name, base in modules.items():')
    injection = "    resource_writes = []\n    if checkpoint_start == 0x117f4dc and bytes(uc.mem_read(0x1455eb6, 1)) == bytes([0x53]):\n        # Unicorn commits a memory-write hook's instruction before stopping.\n        # Continue after that already-recorded xor rather than applying it twice.\n        checkpoint_start = 0x117f4df\n        uc.reg_write(UC_X86_REG_EIP, checkpoint_start)\n        print('Continued after the committed first resource-decryption byte', flush=True)\n    if (0x10000000 <= checkpoint_start < 0x1055a000\n            and read32(0x30fdf08) == 0x1185b9f\n            and [read32(0x30fdf0c + 4*i) for i in range(3)] == [0x10000000, 1, 0]):\n        # Same bounded external-DLL initializer model as the retained analysis;\n        # this does not modify any source or establish full runtime behavior.\n        uc.reg_write(UC_X86_REG_ESP, 0x30fdf18)\n        uc.reg_write(UC_X86_REG_EBP, 0x30fdf3c)\n        uc.reg_write(UC_X86_REG_EAX, 1)\n        uc.mem_write(0, struct.pack('<I', 0x30fdff8))\n        checkpoint_start = 0x1185b9f\n        uc.reg_write(UC_X86_REG_EIP, checkpoint_start)\n        call_log.append({'model_action': 'External DLL initializer return at verified loader boundary',\n                         'source_modified': False, 'runtime_validation': False})\n        print('Modeled isolated external-DLL initializer return at verified boundary', flush=True)\n    if checkpoint_start == 0x112aeca and read32(uc.reg_read(UC_X86_REG_EDI) + 0x80) != 0:\n        # Existing model recovery: a time-sliced resolver retained its own lock.\n        uc.mem_write(uc.reg_read(UC_X86_REG_EDI) + 0x80, bytes(4))\n        print('Released interrupted model-only VM resolver lock', flush=True)\n    if checkpoint_input != checkpoint:\n        # Candidate directory values at the stage preceding native decompression.\n        uc.mem_write(0x74b6b0, struct.pack('<4I', 0x15ee000, 9694896, 1252, 0))\n    def watch_resource(machine, access, address, size, value, context):\n        pc = machine.reg_read(UC_X86_REG_EIP)\n        registers = {\n            name: hex(machine.reg_read(reg))\n            for name, reg in [('eax', UC_X86_REG_EAX), ('ebx', UC_X86_REG_EBX),\n                              ('ecx', UC_X86_REG_ECX), ('edx', UC_X86_REG_EDX),\n                              ('esi', UC_X86_REG_ESI), ('edi', UC_X86_REG_EDI),\n                              ('ebp', UC_X86_REG_EBP), ('esp', UC_X86_REG_ESP)]\n        }\n        row = {'pc': hex(pc), 'address': hex(address), 'size': size,\n               'value': hex(value), 'registers': registers,\n               'before': bytes(machine.mem_read(address, size)).hex(),\n               'code': bytes(machine.mem_read(pc, 64)).hex()}\n        resource_writes.append(row)\n        if 0x1455800 <= address < 0x1456e40:\n            return\n        failures.append({'resource_writer_captured': row})\n        machine.emu_stop()\n    def before_resource_copy(machine, address, size, context):\n        if bytes(machine.mem_read(address, 6)) == bytes.fromhex('8bbd0d10580a'):\n            failures.append({'reached_original_directory_restore': hex(address)})\n            machine.emu_stop()\n    uc.hook_add(UC_HOOK_MEM_WRITE, watch_resource, begin=0x74b6b0, end=0x74b6bf)\n    uc.hook_add(UC_HOOK_MEM_WRITE, watch_resource, begin=0x4000d8, end=0x4000df)\n    uc.hook_add(UC_HOOK_MEM_WRITE, watch_resource, begin=0x1455eb3, end=0x1455eb6)\n    uc.hook_add(UC_HOOK_MEM_WRITE, watch_resource, begin=0x1456e34, end=0x1456e37)\n    uc.hook_add(UC_HOOK_CODE, before_resource_copy, begin=0x1456e12, end=0x1456e12)\n"
    source = replace_once(source, '    if not threads:\n', injection + '    if not threads:\n')
    source = replace_once(source, "    (WORK / 'static-image-progress.bin').write_bytes", "    (STAGE / 'static-image-progress.bin').write_bytes")
    source = replace_once(source, "    save(REPORT / 'cpu-resource-unpack-progress.json', result)", "    result['resource_writes'] = resource_writes\n    result['resource_record'] = bytes(uc.mem_read(0x74b6b0, 16)).hex()\n    result['checkpoint_input'] = str(checkpoint_input)\n    save(STAGE / 'resource-origin.json', result)")
    namespace = {'__name__': '__isolated_resource_trace__', '__file__': str(path), 'STAGE': STAGE}
    sys.path.insert(0, str(WORK))
    exec(compile(source, str(path), 'exec'), namespace)
    namespace['UC_HOOK_MEM_WRITE'] = __import__('unicorn').UC_HOOK_MEM_WRITE
    namespace['UC_HOOK_CODE'] = __import__('unicorn').UC_HOOK_CODE
    sys.argv.append('--until-native-code')
    namespace['main']()
if __name__ == '__main__':
    main()
