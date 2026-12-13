"""Record this title's resource-backup transforms in the isolated CPU model.

No game process is opened, launched, or modified. All host APIs remain modeled.
"""
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
STAGE = WORK / 'cpu-backup-layers-v1'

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
    injection = "    previous_trace = STAGE / 'backup-layers.json'\n    resource_writes = (json.loads(previous_trace.read_text(encoding='utf-8'))['resource_writes']\n                       if previous_trace.exists() else [])\n    instruction_samples = (json.loads(previous_trace.read_text(encoding='utf-8')).get('instruction_samples', {})\n                           if previous_trace.exists() else {})\n    pending_read = None\n    instruction_hook = None\n    reg_names = [('eax', UC_X86_REG_EAX), ('ebx', UC_X86_REG_EBX),\n                 ('ecx', UC_X86_REG_ECX), ('edx', UC_X86_REG_EDX),\n                 ('esi', UC_X86_REG_ESI), ('edi', UC_X86_REG_EDI),\n                 ('ebp', UC_X86_REG_EBP), ('esp', UC_X86_REG_ESP)]\n    if (0x10000000 <= checkpoint_start < 0x1055a000\n            and read32(0x30fdf08) == 0x1185b9f\n            and [read32(0x30fdf0c + 4*i) for i in range(3)] == [0x10000000, 1, 0]):\n        uc.reg_write(UC_X86_REG_ESP, 0x30fdf18)\n        uc.reg_write(UC_X86_REG_EBP, 0x30fdf3c)\n        uc.reg_write(UC_X86_REG_EAX, 1)\n        uc.mem_write(0, struct.pack('<I', 0x30fdff8))\n        checkpoint_start = 0x1185b9f\n        uc.reg_write(UC_X86_REG_EIP, checkpoint_start)\n        call_log.append({'model_action': 'External DLL initializer return at verified boundary',\n                         'source_modified': False, 'runtime_validation': False})\n    if checkpoint_start == 0x112aeca and read32(uc.reg_read(UC_X86_REG_EDI) + 0x80) != 0:\n        uc.mem_write(uc.reg_read(UC_X86_REG_EDI) + 0x80, bytes(4))\n    def register_values(machine):\n        return {name: machine.reg_read(reg) for name, reg in reg_names}\n    def watch_read(machine, access, address, size, value, context):\n        nonlocal pending_read, instruction_hook\n        if size != 4:\n            return\n        pc = machine.reg_read(UC_X86_REG_EIP)\n        pending_read = {'address': address, 'pc': pc,\n                        'registers': register_values(machine),\n                        'code': bytes(machine.mem_read(pc, 16)).hex(), 'instructions': []}\n        if instruction_hook is None:\n            instruction_hook = machine.hook_add(UC_HOOK_CODE, watch_instruction)\n    def watch_instruction(machine, address, size, context):\n        if pending_read is not None and len(pending_read['instructions']) < 100:\n            pending_read['instructions'].append(\n                {'pc': address, 'code': bytes(machine.mem_read(address, size)).hex()})\n    def watch_write(machine, access, address, size, value, context):\n        nonlocal pending_read, instruction_hook\n        pc = machine.reg_read(UC_X86_REG_EIP)\n        row = {'pc': pc, 'address': address, 'size': size, 'value': value,\n               'registers': register_values(machine),\n               'before': bytes(machine.mem_read(address, size)).hex(),\n               'code': bytes(machine.mem_read(pc, 16)).hex()}\n        if size == 4 and str(pc) not in instruction_samples and pending_read is not None:\n            instruction_samples[str(pc)] = pending_read\n        pending_read = None\n        if instruction_hook is not None:\n            machine.hook_del(instruction_hook)\n            instruction_hook = None\n        resource_writes.append(row)\n    def before_resource_copy(machine, address, size, context):\n        if bytes(machine.mem_read(address, 6)) == bytes.fromhex('8bbd0d10580a'):\n            failures.append({'reached_original_directory_restore': hex(address)})\n            machine.emu_stop()\n    uc.hook_add(UC_HOOK_MEM_READ, watch_read, begin=0x14557e0, end=0x1456403)\n    uc.hook_add(UC_HOOK_MEM_WRITE, watch_write, begin=0x14557e0, end=0x1456403)\n    uc.hook_add(UC_HOOK_CODE, before_resource_copy, begin=0x1456e12, end=0x1456e12)\n"
    source = replace_once(source, '    if not threads:\n', injection + '    if not threads:\n')
    source = replace_once(source, 'count=10_000_000)', 'count=1_000_000)')
    source = replace_once(source, "    (WORK / 'static-image-progress.bin').write_bytes", "    (STAGE / 'static-image-progress.bin').write_bytes")
    source = replace_once(source, "    print(json.dumps({key: value for key, value in result.items() if key not in ('modeled_api_calls', 'cpu_contexts')}, ensure_ascii=False, indent=2))", '    # The compact result above is sufficient for the console.')
    source = replace_once(source, "    save(REPORT / 'cpu-resource-unpack-progress.json', result)", "    result['resource_writes'] = resource_writes\n    result['instruction_samples'] = instruction_samples\n    result['backup_hex'] = bytes(uc.mem_read(0x14557e0, 0xc24)).hex()\n    result['checkpoint_input'] = str(checkpoint_input)\n    (STAGE / 'backup-layers.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\\n', encoding='utf-8')\n    print(json.dumps({'last_pc': result['last_pc'], 'stopping_conditions': failures,\n                      'writes': len(resource_writes), 'instruction_samples': len(instruction_samples)}, indent=2), flush=True)")
    namespace = {'__name__': '__isolated_backup_trace__', '__file__': str(path), 'STAGE': STAGE}
    sys.path.insert(0, str(WORK))
    exec(compile(source, str(path), 'exec'), namespace)
    import unicorn
    for name in ('UC_HOOK_MEM_READ', 'UC_HOOK_MEM_WRITE', 'UC_HOOK_CODE'):
        namespace[name] = getattr(unicorn, name)
    sys.argv.append('--until-native-code')
    namespace['main']()
if __name__ == '__main__':
    main()
