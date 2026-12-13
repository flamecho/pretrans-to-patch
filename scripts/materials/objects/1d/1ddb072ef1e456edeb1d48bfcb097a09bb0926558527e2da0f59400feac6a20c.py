"""Run the recovered resource consumer against the restored v6 directory.

Only the game function is emulated. CRT, Windows resource APIs, and the
diagnostic logger are local models; no call is forwarded to Windows.
"""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import pefile
WORK = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_5d903f37a7'))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_BLOCK, UC_HOOK_MEM_INVALID
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX, UC_X86_REG_EIP
from build_resource_backup_v6 import STAGE as CANDIDATE, LEAVES, BACKUP_SIZE
from build_menu_overlay_v5 import parse_items, walk, verify_menu_with_windows
STAGE = WORK / 'cpu-resource-backup-v6'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    replay = json.loads((STAGE / 'replay.json').read_text(encoding='utf-8'))
    assert replay['last_pc'] == '0x53bbf4'
    stages = [event['stage'] for event in replay['resource_events']]
    assert stages == ['before_native_restore', 'after_native_restore', 'native_entry']
    image = (STAGE / 'static-image-progress.bin').read_bytes()
    assert image[5388400 - 4194304:5388408 - 4194304] == bytes.fromhex('8b44240481ec0802')
    candidate = (CANDIDATE / 'grimmDC.exe').read_bytes()
    pe = pefile.PE(data=candidate)
    model = Uc(UC_ARCH_X86, UC_MODE_32)
    model.mem_map(4194304, 33554432)
    model.mem_write(4194304, image)
    for section in pe.sections:
        if section.Name.rstrip(b'\x00') in (b'.zhtext', b'.fntdata', b'.fntcode'):
            model.mem_write(4194304 + section.VirtualAddress, section.get_data())
    model.mem_map(1610612736, 262144)
    failures, calls = ([], [])
    heap = 1610678272
    stop, stack = (1610809344, 1610805248)

    def read32(address):
        return struct.unpack('<I', model.mem_read(address, 4))[0]

    def wstr(address):
        units = []
        for index in range(2048):
            unit = bytes(model.mem_read(address + index * 2, 2))
            if unit == b'\x00\x00':
                return b''.join(units).decode('utf-16-le')
            units.append(unit)
        raise ValueError('Unterminated model wide string')
    resource_root = 4194304 + read32(4194304 + read32(4194364) + 136)

    def find_resource(kind, name, language=None):
        directory = resource_root
        for wanted in (kind, name, language):
            counts = struct.unpack('<HH', model.mem_read(directory + 12, 4))
            entries = []
            for index in range(sum(counts)):
                key, destination = struct.unpack('<II', model.mem_read(directory + 16 + index * 8, 8))
                if key & 2147483648:
                    position = resource_root + (key & 2147483647)
                    length = struct.unpack('<H', model.mem_read(position, 2))[0]
                    key = bytes(model.mem_read(position + 2, length * 2)).decode('utf-16-le')
                entries.append((key, destination))
            if wanted is None:
                assert len(entries) == 1
                _, destination = entries[0]
            else:
                selected = [destination for key, destination in entries if key == wanted]
                if not selected:
                    return 0
                destination, = selected
            directory = resource_root + (destination & 2147483647)
        return directory

    def returned(value, argc, cdecl=False):
        esp = model.reg_read(UC_X86_REG_ESP)
        target = read32(esp)
        model.reg_write(UC_X86_REG_EAX, value)
        model.reg_write(UC_X86_REG_ESP, esp + 4 + (0 if cdecl else argc * 4))
        model.reg_write(UC_X86_REG_EIP, target)
    bindings = {5641284: ('wcscpy', 1610612736), 5641304: ('wcschr', 1610612752), 5641288: ('malloc', 1610612768), 5640668: ('FindResourceW', 1610612784), 5640680: ('LoadResource', 1610612800), 5640684: ('LockResource', 1610612816), 5640676: ('SizeofResource', 1610612832)}
    targets = {address: name for name, address in bindings.values()}
    for slot, (_, address) in bindings.items():
        model.mem_write(slot, struct.pack('<I', address))

    def hook(machine, address, size, context):
        nonlocal heap
        if address == 5359296:
            calls.append({'symbol': 'diagnostic_logger', 'modeled_no_host_output': True})
            returned(0, 0, cdecl=True)
            return
        name = targets.get(address)
        if name is None:
            if address >= 1610612736:
                failures.append({'unknown_api': hex(address)})
                machine.emu_stop()
            return
        esp = machine.reg_read(UC_X86_REG_ESP)
        args = [read32(esp + 4 + 4 * i) for i in range(3)]
        event = {'symbol': name}
        calls.append(event)
        if name == 'wcscpy':
            machine.mem_write(args[0], (wstr(args[1]) + '\x00').encode('utf-16-le'))
            returned(args[0], 2, cdecl=True)
        elif name == 'wcschr':
            text = wstr(args[0])
            index = text.find(chr(args[1]))
            returned(args[0] + index * 2 if index >= 0 else 0, 2, cdecl=True)
        elif name == 'malloc':
            assert 0 < args[0] <= 4096
            result = heap
            heap += args[0] + 15 & ~15
            returned(result, 1, cdecl=True)
        elif name == 'FindResourceW':
            assert args[0] in (0, 4194304)
            kind = args[2] if args[2] < 65536 else wstr(args[2])
            item = args[1] if args[1] < 65536 else wstr(args[1])
            leaf = find_resource(kind, item)
            event.update({'type': kind, 'name': item, 'leaf_va': hex(leaf)})
            returned(leaf, 3)
        elif name == 'LoadResource':
            assert args[0] in (0, 4194304)
            returned(4194304 + read32(args[1]), 2)
        elif name == 'LockResource':
            returned(args[0], 1)
        elif name == 'SizeofResource':
            assert args[0] in (0, 4194304)
            returned(read32(args[1] + 4), 2)

    def invalid(machine, access, address, size, value, context):
        failures.append({'pc': hex(machine.reg_read(UC_X86_REG_EIP)), 'address': hex(address)})
        return False
    model.hook_add(UC_HOOK_BLOCK, hook)
    model.hook_add(UC_HOOK_MEM_INVALID, invalid)
    assert wstr(5881080) == '/EXEC/EXEC'
    model.mem_write(stack, struct.pack('<2I', stop, 5881080))
    model.reg_write(UC_X86_REG_ESP, stack)
    model.emu_start(5388400, stop, timeout=5000000, count=200000)
    assert model.reg_read(UC_X86_REG_EIP) == stop and (not failures)
    stream = model.reg_read(UC_X86_REG_EAX)
    pointer, length, position = struct.unpack('<3I', model.mem_read(stream, 12))
    script = (WORK / 'patch-payload/main_script/translated-full-exec.dat').read_bytes()
    assert pointer == 27189248 and length == len(script) and (position == 0)
    assert bytes(model.mem_read(pointer, length)) == script
    resources = []
    for key, relative, expected_rva, expected_size in LEAVES:
        kind, name, language = key.split('/')
        kind = 'EXEC' if kind == 'EXEC' else 4
        leaf = find_resource(kind, name, int(language))
        assert leaf == resource_root + relative
        rva, size = struct.unpack('<II', model.mem_read(leaf, 8))
        assert (rva, size) == (expected_rva, expected_size)
        blob = bytes(model.mem_read(4194304 + rva, size))
        row = {'resource': key, 'rva': rva, 'bytes': size, 'sha256': sha(blob)}
        if kind == 4:
            tree, end = parse_items(blob, 4)
            assert end == len(blob)
            labels = list(walk(tree))
            assert not any((any(('\u3040' <= ch <= 'ヿ' for ch in label)) for label in labels))
            windows_labels = verify_menu_with_windows(blob)
            assert windows_labels == labels
            row['chinese_labels'] = labels
            row['windows_template_readback'] = True
        resources.append(row)
    result = {'candidate_sha256': sha(candidate), 'native_provider_entry': '0x523870', 'actual_loader_path': '/EXEC/EXEC', 'native_stream_pointer': hex(pointer), 'native_stream_bytes': length, 'native_stream_sha256': sha(script), 'byte_exact_translated_stream': True, 'modeled_calls': calls, 'restored_resources': resources, 'failures': failures, 'game_launched': False, 'host_game_api_calls_forwarded': False, 'menu_template_inspected_with_windows': True, 'runtime_tested': False}
    (STAGE / 'native-consumer-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items() if key not in ('modeled_calls', 'restored_resources')}, indent=2), flush=True)
if __name__ == '__main__':
    main()
