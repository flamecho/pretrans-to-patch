"""Resume the isolated PE resource-loader state with a translated resource."""
import sys
from pathlib import Path
from probe_script_resource_overlay import WORK, STAGE, build, overlay, readback

def main():
    import unicorn
    candidate = build()
    source_path = WORK / 'cpu_unpack_analysis.py'
    source = source_path.read_text(encoding='utf-8')
    changes = {"checkpoint = WORK / 'cpu-analysis-checkpoint-native-exports-v4.pkl.gz'": "checkpoint = WORK / 'cpu-analysis-checkpoint-native-exports-v4.pkl.gz'", "checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'": 'checkpoint_input = checkpoint', 'checkpoint_start = uc.reg_read(UC_X86_REG_EIP)': "checkpoint_start = uc.reg_read(UC_X86_REG_EIP)\n        mutation = overlay(uc, CANDIDATE, read32)\n        writes = []\n        def watch(machine, access, address, size, value, context):\n            if len(writes) < 200:\n                writes.append({'pc': hex(machine.reg_read(UC_X86_REG_EIP)),\n                               'address': hex(address), 'size': size, 'value': hex(value)})\n        uc.hook_add(UC_HOOK_MEM_WRITE, watch, begin=0x74bbe0, end=0x74bbe0 + 9694896)\n        uc.hook_add(UC_HOOK_MEM_WRITE, watch, begin=BASE_RESOURCE_RECORD, end=BASE_RESOURCE_RECORD + 15)", 'elif address == 0x2300000': "elif address == 0x53bbf4:\n            threads[current_thread]['done'] = True\n            yielded = True\n            uc.emu_stop()\n        elif address == 0x2300000:", 'deadline = time.monotonic() + 50': 'deadline = time.monotonic() + 110'}
    for before, after in changes.items():
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    marker = "    (WORK / 'static-image-progress.bin').write_bytes"
    assert source.count(marker) == 1
    source = source.split(marker, 1)[0] + "\n    result = {'last_pc': hex(uc.reg_read(UC_X86_REG_EIP)),\n              'stopping_conditions': failures, 'runtime_writes': writes,\n              'proposed_resource': mutation, 'resource_readback': readback(uc, mutation),\n              'contexts': [{'index': index, 'pc': hex(next((uc.reg_read(UC_X86_REG_EIP)\n                           if index == current_thread else 0 for _ in [0]))) ,\n                           'done': thread['done'], 'waiting': thread.get('waiting'),\n                           'wake_at': thread.get('wake_at')}\n                           for index, thread in enumerate(threads)],\n              'game_launched': False}\n    (STAGE / 'v4-replay.json').write_text(json.dumps(result, indent=2), encoding='utf-8')\n    print(json.dumps(result, indent=2), flush=True)\n"
    source = 'BASE_RESOURCE_RECORD = 0x400000 + 0x34B6B0\nCANDIDATE = CANDIDATE_BYTES\n'.replace('CANDIDATE_BYTES', repr(candidate)) + source
    namespace = {'__file__': str(source_path), 'BASE_RESOURCE_RECORD': 4194304 + 3454640, 'CANDIDATE': candidate, 'overlay': overlay, 'readback': readback, 'STAGE': STAGE, 'WORK': WORK, 'UC_HOOK_MEM_WRITE': unicorn.UC_HOOK_MEM_WRITE}
    sys.argv.append('--until-native-code')
    exec(compile(source, str(source_path), 'exec'), namespace)
    namespace['main']()
if __name__ == '__main__':
    sys.path.insert(0, str(WORK / '_embedded_font_verification_deps'))
    main()
