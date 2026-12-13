"""Bounded CPU-only packed-resource inspection; never execute host/game code."""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from collections import deque, Counter
import json
import hashlib
import pickle
import gzip
import struct
import sys
import time
import ntpath
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import GAME, REPORT, save, progress
sys.path.insert(0, _ptp_config.value('input_a577a0d685'))
from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_32, UC_HOOK_BLOCK, UC_HOOK_MEM_INVALID
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_EBP, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EBX, UC_X86_REG_EDX, UC_X86_REG_ECX, UC_X86_REG_EFLAGS

def u32(raw, off=0):
    return struct.unpack_from('<I', raw, off)[0]

def pe_info(raw):
    pe = u32(raw, 60)
    opt = pe + 24
    count = struct.unpack_from('<H', raw, pe + 6)[0]
    opt_size = struct.unpack_from('<H', raw, pe + 20)[0]
    assert struct.unpack_from('<H', raw, opt)[0] == 267
    sections = []
    for index in range(count):
        off = opt + opt_size + index * 40
        vs, va, rs, rp = struct.unpack_from('<4I', raw, off + 8)
        sections.append((va, vs, rp, rs))
    return (opt, sections, u32(raw, opt + 56))

def main():
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(4194304, 33554432)
    source = (GAME / 'grimmDC.exe').read_bytes()
    opt, sections, size = pe_info(source)
    uc.mem_write(4194304, source[:4096])
    for va, vs, rp, rs in sections:
        uc.mem_write(4194304 + va, source[rp:rp + rs])
    uc.mem_write(17887252, (WORK / 'decoded-stage-two.bin').read_bytes())
    uc.mem_map(50331648, 1048576)
    uc.mem_map(0, 65536)
    api = {}
    exports = {}
    modules = {}
    call_log = []
    failures = []
    last = deque(maxlen=16)
    heap = 83886080
    clock = 123456
    api_counts = Counter()
    threads = []
    current_thread = 0
    yielded = False
    next_thread_stack = 67108864
    events = {}
    next_event = 32768
    virtual_imports = {}
    virtual_import_base = 1660944384
    virtual_files = {}
    next_file_handle = 40960

    def bind_module_imports():
        """Bind copied system DLL IATs to symbolic APIs, never execute DLL code."""
        if not virtual_imports:
            uc.mem_map(virtual_import_base, 65536)
        for module_name, base in list(modules.items()):
            pe = read32(base + 60)
            descriptor = read32(base + pe + 24 + 104)
            if not descriptor:
                continue
            cursor = base + descriptor
            while read32(cursor + 12):
                original, stamp, fwd, name_rva, thunk = struct.unpack('<5I', uc.mem_read(cursor, 20))
                if not original:
                    cursor += 20
                    continue
                imported_module = cstr(base + name_rva).lower()
                index = 0
                while True:
                    key = read32(base + original + index * 4)
                    if not key:
                        break
                    symbol = key & 65535 if key & 2147483648 else cstr(base + key + 2)
                    imported_base = modules.get(imported_module)
                    address = exports.get((imported_base, symbol))
                    if address is None:
                        identity = (imported_module, symbol)
                        if identity not in virtual_imports:
                            address = virtual_import_base + len(virtual_imports) * 16
                            virtual_imports[identity] = address
                            api[address] = (imported_module, symbol)
                        address = virtual_imports[identity]
                    uc.mem_write(base + thunk + index * 4, struct.pack('<I', address))
                    index += 1
                cursor += 20

    def make_thread(entry, parameter):
        nonlocal next_thread_stack
        caller = uc.context_save()
        bottom = next_thread_stack
        next_thread_stack += 131072
        uc.mem_map(bottom, 65536)
        stack = bottom + 65280
        uc.mem_write(stack, struct.pack('<2I', 36700160, parameter))
        uc.reg_write(UC_X86_REG_ESP, stack)
        uc.reg_write(UC_X86_REG_EIP, entry)
        uc.reg_write(UC_X86_REG_EFLAGS, 514)
        threads.append({'context': uc.context_save(), 'entry': entry, 'parameter': parameter, 'fs0': 4294967295, 'done': False, 'waiting': None, 'wake_at': None})
        uc.context_restore(caller)
        return 2304 + len(threads)

    def read32(address):
        return u32(uc.mem_read(address, 4))

    def cstr(address):
        result = bytearray()
        for index in range(1024):
            value = uc.mem_read(address + index, 1)
            if value == b'\x00':
                return result.decode('ascii')
            result.extend(value)
        raise ValueError('Unterminated API string')

    def load_module(name):
        name = Path(name).name.lower()
        if not name.endswith('.dll'):
            name += '.dll'
        if name in modules:
            return modules[name]
        path = Path(_ptp_config.value('input_eef926d3e0')) / name
        if not path.is_file():
            return 0
        raw = path.read_bytes()
        opt, sections, size = pe_info(raw)
        base = 1979711488 - len(modules) * 16777216
        while any((begin <= base + (size + 65535 & ~65535) + 65535 and base <= end for begin, end, perm in uc.mem_regions())):
            base -= 16777216
        uc.mem_map(base, size + 65535 & ~65535)
        uc.mem_write(base, raw[:4096])
        for va, vs, rp, rs in sections:
            uc.mem_write(base + va, raw[rp:rp + rs])
        modules[name] = base
        exp = u32(raw, opt + 96)
        if not exp:
            return base
        ordinal_base = read32(base + exp + 16)
        nfunc = read32(base + exp + 20)
        names = read32(base + exp + 24)
        eat, npt, ords = (read32(base + exp + off) for off in (28, 32, 36))
        stubs = base + (size + 65535 & ~65535)
        uc.mem_map(stubs, 65536)
        for i in range(nfunc):
            address = base + read32(base + eat + i * 4)
            api[address] = (name, f'#{i + ordinal_base}')
            exports[base, i + ordinal_base] = address
        for i in range(names):
            symbol = cstr(base + read32(base + npt + i * 4))
            ordinal = struct.unpack('<H', uc.mem_read(base + ords + i * 2, 2))[0]
            address = base + read32(base + eat + ordinal * 4)
            exports[base, symbol] = address
            api[address] = (name, symbol)
        return base
    kernel = load_module('kernel32')
    import_rva = u32(source, opt + 104)
    cursor = 4194304 + import_rva
    while read32(cursor + 12):
        original, stamp, forwarder, name_rva, thunk = struct.unpack('<5I', uc.mem_read(cursor, 20))
        module = load_module(cstr(4194304 + name_rva))
        index = 0
        while True:
            key = read32(4194304 + (original or thunk) + index * 4)
            if not key:
                break
            symbol = key & 65535 if key & 2147483648 else cstr(4194304 + key + 2)
            address = exports[module, symbol]
            uc.mem_write(4194304 + thunk + index * 4, struct.pack('<I', address))
            index += 1
        cursor += 20
    ebp = 17887252 - 173539328 & 4294967295
    for off in (173543905, 173543729):
        uc.mem_write(ebp + off & 4294967295, struct.pack('<I', kernel))
    ntdll = load_module('ntdll')
    bind_module_imports()
    uc.reg_write(UC_X86_REG_EBP, ebp)
    uc.reg_write(UC_X86_REG_ESP, 51372032)
    uc.reg_write(UC_X86_REG_EAX, kernel)

    def return_api(value, arguments):
        stack = uc.reg_read(UC_X86_REG_ESP)
        target = read32(stack)
        uc.reg_write(UC_X86_REG_EAX, value & 4294967295)
        uc.reg_write(UC_X86_REG_ESP, stack + 4 + arguments * 4)
        uc.reg_write(UC_X86_REG_EIP, target)

    def hook(uc, address, size, context):
        nonlocal heap, clock, yielded, next_event, next_file_handle
        last.append(hex(address))
        if address in api:
            module, symbol = api[address]
            stack = uc.reg_read(UC_X86_REG_ESP)
            args = [read32(stack + 4 + i * 4) for i in range(6)]
            api_counts[symbol] += 1
            if symbol not in ('timeGetTime', 'GetTickCount', 'Sleep', 'WaitForSingleObject', 'VirtualQuery', 'lstrcmpiA') or api_counts[symbol] <= 2:
                call_log.append({'module': module, 'symbol': symbol, 'arguments': [hex(a) for a in args]})
            if symbol == 'GetProcAddress':
                key = args[1] if args[1] < 65536 else cstr(args[1])
                call_log[-1]['requested_symbol'] = key
                address = exports.get((args[0], key), 0)
                if not address and key == 'lstrcpy':
                    address = exports.get((args[0], 'lstrcpyA'), 0)
                return_api(address, 2)
            elif symbol in ('LoadLibraryA', 'LoadLibraryExA', 'GetModuleHandleA'):
                name = cstr(args[0]) if args[0] else None
                call_log[-1]['requested_module'] = name
                return_api(load_module(name) if name else 4194304, 3 if symbol == 'LoadLibraryExA' else 1)
            elif symbol == 'VirtualProtect':
                if args[3]:
                    uc.mem_write(args[3], struct.pack('<I', 64))
                return_api(1, 4)
            elif symbol == 'VirtualQuery':
                assert args[2] >= 28
                target = args[0]
                if target > 2147352576:
                    return_api(0, 3)
                    return
                region = next(((begin, end + 1) for begin, end, perm in uc.mem_regions() if begin <= target <= end and begin != 0), None)
                if region:
                    begin, end = region
                    allocation = next((base for base in modules.values() if base <= target < base + 16777216), begin)
                    if 4194304 <= target < 37748736:
                        allocation = 4194304
                    values = (begin, allocation, 64, end - begin, 4096, 64, 16777216)
                else:
                    next_mapped = min((begin for begin, end, perm in uc.mem_regions() if begin > target), default=2147418112)
                    base = target & ~65535
                    values = (base, 0, 0, max(65536, next_mapped - base), 65536, 1, 0)
                uc.mem_write(args[1], struct.pack('<7I', *values))
                return_api(28, 3)
            elif symbol == 'VirtualAlloc':
                allocation_size = args[1] + 4095 & ~4095
                assert 0 < allocation_size <= 67108864
                pointer = args[0] or heap
                begin, end = (pointer & ~4095, pointer + args[1] + 4095 & ~4095)
                for page in range(begin, end, 4096):
                    if not any((b <= page <= e for b, e, perm in uc.mem_regions())):
                        uc.mem_map(page, 4096)
                if not args[0]:
                    heap = end + 131071 & ~65535
                return_api(pointer, 4)
            elif symbol == 'VirtualFree':
                return_api(1, 3)
            elif symbol == 'FreeLibrary':
                return_api(1, 1)
            elif symbol == 'GetVersion':
                return_api(498139398, 0)
            elif symbol in ('GetTickCount', 'timeGetTime'):
                clock += 1
                return_api(clock, 0)
            elif symbol == 'Sleep':
                return_api(0, 1)
                threads[current_thread]['wake_at'] = clock + args[0]
                yielded = True
                uc.emu_stop()
            elif symbol == 'IsDebuggerPresent':
                return_api(0, 0)
            elif symbol == 'CheckRemoteDebuggerPresent':
                uc.mem_write(args[1], b'\x00' * 4)
                return_api(1, 2)
            elif symbol in ('IsBadReadPtr', 'IsBadWritePtr', 'IsBadCodePtr'):
                length = 1 if symbol == 'IsBadCodePtr' else args[1]
                mapped = any((begin <= args[0] and args[0] + length <= end + 1 for begin, end, perm in uc.mem_regions()))
                return_api(0 if mapped else 1, 1 if symbol == 'IsBadCodePtr' else 2)
            elif symbol == 'lstrlenA':
                return_api(len(cstr(args[0])), 1)
            elif symbol == 'lstrcpyA':
                raw = cstr(args[1]).encode('ascii') + b'\x00'
                uc.mem_write(args[0], raw)
                return_api(args[0], 2)
            elif symbol == 'lstrcpynA':
                assert args[2] > 0
                raw = cstr(args[1]).encode('ascii')[:args[2] - 1] + b'\x00'
                uc.mem_write(args[0], raw)
                return_api(args[0], 3)
            elif symbol == 'PathAddExtensionA':
                path, extension = (cstr(args[0]), cstr(args[1]))
                changed = not Path(path).suffix
                if changed:
                    uc.mem_write(args[0], (path + extension).encode('ascii') + b'\x00')
                return_api(int(changed), 2)
            elif symbol == 'PathCombineA':
                left, right = (cstr(args[1]) if args[1] else '', cstr(args[2]) if args[2] else '')
                combined = ntpath.normpath(ntpath.join(left, right))
                uc.mem_write(args[0], combined.encode('ascii') + b'\x00')
                return_api(args[0], 3)
            elif symbol in ('lstrcmpiA', 'lstrcmpA'):
                left, right = (cstr(args[0]), cstr(args[1]))
                if symbol == 'lstrcmpiA':
                    left, right = (left.lower(), right.lower())
                return_api((left > right) - (left < right), 2)
            elif symbol in ('GetLocalTime', 'GetSystemTime'):
                uc.mem_write(args[0], struct.pack('<8H', 2026, 12, 0, 6, 15, 10, 0, 0))
                return_api(0, 1)
            elif symbol == 'CreateFileA':
                filename = cstr(args[0])
                call_log[-1]['path'] = filename
                if filename.startswith('\\\\.\\'):
                    return_api(4294967295, 7)
                elif filename.replace('/', '\\').lower() == _ptp_config.value('input_b26e62be56') and args[1] == 2147483648 and (args[4] == 3):
                    handle = next_file_handle
                    next_file_handle += 1
                    virtual_files[handle] = {'path': filename, 'cursor': 0, 'bytes': Path(_ptp_config.value('input_adb3bae9c5')).read_bytes()}
                    call_log[-1]['model_action'] = 'Read-only x86 DLL bytes in isolated virtual file'
                    return_api(handle, 7)
                else:
                    failures.append({'unmodeled_file_access': filename})
                    uc.emu_stop()
            elif symbol == 'GetFileSize':
                assert args[0] in virtual_files
                length = len(virtual_files[args[0]]['bytes'])
                if args[1]:
                    uc.mem_write(args[1], struct.pack('<I', length >> 32))
                return_api(length, 2)
            elif symbol == 'ReadFile':
                assert args[0] in virtual_files and (not args[4])
                item = virtual_files[args[0]]
                chunk = item['bytes'][item['cursor']:item['cursor'] + args[2]]
                if chunk:
                    uc.mem_write(args[1], chunk)
                item['cursor'] += len(chunk)
                if args[3]:
                    uc.mem_write(args[3], struct.pack('<I', len(chunk)))
                if chunk == Path(_ptp_config.value('input_adb3bae9c5')).read_bytes()[489664:489696]:
                    api[args[1]] = ('ntdll.dll', 'NtQueryInformationProcess')
                return_api(1, 5)
            elif symbol == 'SetFilePointer':
                assert args[0] in virtual_files and (not args[2]) and (args[3] in (0, 1, 2))
                item = virtual_files[args[0]]
                distance = struct.unpack('<i', struct.pack('<I', args[1]))[0]
                origin = (0, item['cursor'], len(item['bytes']))[args[3]]
                assert origin + distance >= 0
                item['cursor'] = origin + distance
                return_api(item['cursor'], 4)
            elif symbol == 'GetCommandLineA':
                uc.mem_write(8192, b'grimmDC.exe\x00')
                return_api(8192, 0)
            elif symbol == 'GetCurrentDirectoryA':
                value = _ptp_config.bytes_value('binary_data_bf5b9e4dc6')
                assert args[0] >= len(value)
                uc.mem_write(args[1], value)
                return_api(len(value) - 1, 2)
            elif symbol == 'SetCurrentDirectoryA':
                call_log[-1]['virtual_directory'] = cstr(args[0])
                return_api(1, 1)
            elif symbol in ('GetSystemDirectoryA', 'GetWindowsDirectoryA'):
                value = _ptp_config.bytes_value('binary_data_2f205f272a') if symbol == 'GetSystemDirectoryA' else _ptp_config.bytes_value('binary_data_b746acd6ac')
                assert args[1] >= len(value)
                uc.mem_write(args[0], value)
                return_api(len(value) - 1, 2)
            elif symbol == 'GetModuleFileNameA':
                module_name = next((name for name, base in modules.items() if base == args[0]), None)
                value = _ptp_config.bytes_value('binary_data_a40ce60077') + module_name.encode('ascii') + b'\x00' if module_name else _ptp_config.bytes_value('binary_data_3a1f7da93f')
                assert args[2] >= len(value)
                uc.mem_write(args[1], value)
                return_api(len(value) - 1, 3)
            elif symbol == 'SHGetSpecialFolderPathA':
                assert args[2] == 26
                uc.mem_write(args[1], _ptp_config.bytes_value('binary_data_32c1a0f64b'))
                return_api(1, 4)
            elif symbol == 'CreateDirectoryA':
                call_log[-1]['virtual_directory'] = cstr(args[0])
                return_api(1, 2)
            elif symbol == 'GetFileAttributesA':
                call_log[-1]['virtual_path'] = cstr(args[0])
                return_api(4294967295, 1)
            elif symbol == 'GetProcessHeap':
                return_api(65536, 0)
            elif symbol in ('HeapAlloc', 'RtlAllocateHeap'):
                allocation_size = args[2] + 65535 & ~65535
                assert 0 < allocation_size <= 67108864
                pointer = heap
                uc.mem_map(pointer, allocation_size)
                heap += allocation_size + 65536
                return_api(pointer, 3)
            elif symbol in ('HeapFree', 'RtlFreeHeap'):
                return_api(1, 3)
            elif symbol == 'GetVersionExA':
                structure_size = read32(args[0])
                assert structure_size in (148, 156)
                uc.mem_write(args[0] + 4, struct.pack('<4I', 6, 1, 7601, 2))
                return_api(1, 1)
            elif symbol in ('RegOpenKeyA', 'RegOpenKeyExA'):
                call_log[-1]['key'] = cstr(args[1])
                return_api(2, 3 if symbol == 'RegOpenKeyA' else 5)
            elif symbol == 'RegCloseKey':
                return_api(0, 1)
            elif symbol in ('GetNativeSystemInfo', 'GetSystemInfo'):
                uc.mem_write(args[0], struct.pack('<HH7IHH', 0, 0, 4096, 65536, 2147352576, 1, 1, 586, 65536, 6, 14857))
                return_api(0, 1)
            elif symbol == 'IsWow64Process':
                uc.mem_write(args[1], struct.pack('<I', 0))
                return_api(1, 2)
            elif symbol in ('GetCurrentProcess', 'GetCurrentThread', 'GetCurrentProcessId', 'GetCurrentThreadId'):
                return_api(4294967295 if symbol == 'GetCurrentProcess' else 1234, 0)
            elif symbol == 'CloseHandle':
                virtual_files.pop(args[0], None)
                return_api(1, 1)
            elif symbol == 'CreateToolhelp32Snapshot':
                return_api(28673, 2)
            elif symbol in ('Process32First', 'Process32Next', 'Process32FirstW', 'Process32NextW', 'Module32First', 'Module32Next', 'Module32FirstW', 'Module32NextW'):
                return_api(0, 2)
            elif symbol in ('NtQuerySystemInformation', 'ZwQuerySystemInformation'):
                assert args[0] == 11
                if args[1] and args[2] >= 4:
                    uc.mem_write(args[1], b'\x00' * 4)
                if args[3]:
                    uc.mem_write(args[3], struct.pack('<I', 4))
                return_api(0, 4)
            elif symbol in ('NtQueryInformationProcess', 'ZwQueryInformationProcess'):
                assert args[1] == 7 and args[3] == 4
                uc.mem_write(args[2], b'\x00' * 4)
                if args[4]:
                    uc.mem_write(args[4], struct.pack('<I', 4))
                return_api(0, 5)
            elif symbol in ('NtSetInformationThread', 'ZwSetInformationThread'):
                assert args[1:4] == [17, 0, 0]
                return_api(0, 4)
            elif symbol == 'CreateEventA':
                handle = next_event
                next_event += 1
                events[handle] = {'manual': bool(args[1]), 'signaled': bool(args[2])}
                return_api(handle, 4)
            elif symbol in ('SetEvent', 'ResetEvent'):
                assert args[0] in events, hex(args[0])
                event = events[args[0]]
                event['signaled'] = symbol == 'SetEvent'
                if event['signaled']:
                    for thread in threads:
                        if thread.get('waiting') == args[0]:
                            thread['waiting'] = None
                            thread['wake_at'] = None
                            if not event['manual']:
                                event['signaled'] = False
                                break
                return_api(1, 1)
            elif symbol == 'WaitForSingleObject':
                if args[0] in events:
                    event = events[args[0]]
                    if event['signaled']:
                        if not event['manual']:
                            event['signaled'] = False
                    else:
                        threads[current_thread]['waiting'] = args[0]
                        threads[current_thread]['wake_at'] = None if args[1] == 4294967295 else clock + args[1]
                else:
                    raise ValueError(f'Unmodeled wait handle {args[0]:#x}')
                return_api(0, 2)
                yielded = True
                uc.emu_stop()
            elif symbol in ('InitializeCriticalSection', 'DeleteCriticalSection', 'EnterCriticalSection', 'LeaveCriticalSection'):
                return_api(0, 1)
            elif symbol == 'InitializeCriticalSectionAndSpinCount':
                return_api(1, 2)
            elif symbol == 'OutputDebugStringA':
                return_api(0, 1)
            elif symbol in ('GetForegroundWindow', 'GetActiveWindow'):
                return_api(0, 0)
            elif symbol in ('FindWindowA', 'FindWindowW'):
                return_api(0, 2)
            elif symbol in ('GetWindowTextA', 'GetClassNameA'):
                if args[2]:
                    uc.mem_write(args[1], b'\x00')
                return_api(0, 3)
            elif symbol == 'CreateThread':
                handle = make_thread(args[2], args[3])
                call_log[-1]['model_action'] = 'Scheduled isolated CPU context; no host thread or code execution.'
                if args[5]:
                    uc.mem_write(args[5], struct.pack('<I', handle))
                return_api(handle, 6)
            elif symbol in ('SetThreadPriority', 'SetPriorityClass'):
                return_api(1, 2)
            elif symbol == 'ExitThread':
                threads[current_thread]['done'] = True
                yielded = True
                uc.emu_stop()
            else:
                failures.append({'unsupported_modeled_api': symbol, 'module': module})
                uc.emu_stop()
        elif address == 36700160:
            threads[current_thread]['done'] = True
            yielded = True
            uc.emu_stop()
        elif not (17887252 <= address < 21484024 or 83886080 <= address < 536870912):
            failures.append({'left_unpacker': hex(address)})
            uc.emu_stop()

    def invalid(uc, access, address, size, value, context):
        failures.append({'invalid_access': hex(address), 'pc': hex(uc.reg_read(UC_X86_REG_EIP))})
        return False
    checkpoint = WORK / 'cpu-analysis-checkpoint-native-exports-v4.pkl.gz'
    checkpoint_start = None
    checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'
    if checkpoint_input.exists():
        with gzip.open(checkpoint_input, 'rb') as stream:
            restored = pickle.load(stream)
        for begin, end, permissions in list(uc.mem_regions()):
            uc.mem_unmap(begin, end - begin + 1)
        for begin, length, permissions, raw in restored['memory']:
            uc.mem_map(begin, length, permissions)
            uc.mem_write(begin, raw)
        uc.context_restore(restored['context'])
        api = restored['api']
        exports = restored['exports']
        modules = restored['modules']
        heap = restored['heap']
        clock = restored['clock']
        threads = restored.get('threads', [])
        current_thread = restored.get('current_thread', 0)
        next_thread_stack = restored.get('next_thread_stack', 67108864)
        events = restored.get('events', {})
        next_event = restored.get('next_event', 32768)
        virtual_imports = restored.get('virtual_imports', {})
        virtual_files = restored.get('virtual_files', {})
        next_file_handle = restored.get('next_file_handle', 40960)
        checkpoint_start = uc.reg_read(UC_X86_REG_EIP)
        print('Resumed CPU-only checkpoint', hex(checkpoint_start), flush=True)
        if checkpoint_start == 110384821:
            assert read32(51371784) == 18373535
            assert [read32(51371788 + 4 * i) for i in range(3)] == [95682560, 1, 0]
            uc.reg_write(UC_X86_REG_ESP, 51371800)
            uc.reg_write(UC_X86_REG_EBP, 51371836)
            uc.reg_write(UC_X86_REG_EAX, 1)
            uc.mem_write(0, struct.pack('<I', 51372024))
            checkpoint_start = 18373535
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
            call_log.append({'model_action': 'Isolated external DLL initializer return only', 'module': 'sarcheck.dll', 'source_modified': False})
        if checkpoint_start == 5 and read32(uc.reg_read(UC_X86_REG_ESP)) == 97135454:
            expected = Path(_ptp_config.value('input_adb3bae9c5')).read_bytes()[489664:489696]
            assert bytes(uc.mem_read(97135430, 32)) == expected
            api[97135430] = ('ntdll.dll', 'NtQueryInformationProcess')
            uc.reg_write(UC_X86_REG_ESP, uc.reg_read(UC_X86_REG_ESP) + 4)
            checkpoint_start = 97135430
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
        if checkpoint_start == 18372836 and uc.reg_read(UC_X86_REG_EBX) == 101318656:
            frame = uc.reg_read(UC_X86_REG_EBP)
            record = read32(frame + 8)
            raw_base, raw_size, image_base = (read32(record + 4), read32(record + 8), read32(record + 20))
            raw = bytes(uc.mem_read(raw_base, raw_size))
            embedded_opt, embedded_sections, embedded_size = pe_info(raw)
            assert image_base == 95682560 and embedded_size == 5611520
            uc.mem_write(image_base, b'\x00' * embedded_size)
            headers = u32(raw, embedded_opt + 60)
            uc.mem_write(image_base, raw[:headers])
            for va, vs, rp, rs in embedded_sections:
                uc.mem_write(image_base + va, raw[rp:rp + rs])
            uc.reg_write(UC_X86_REG_EAX, read32(frame - 8))
            checkpoint_start = 18372787
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
            print('Reconstructed isolated embedded PE using native section records after commit-model repair', flush=True)
        if checkpoint_start == 65335 and read32(51371956) == 21173069:
            expected = Path(_ptp_config.value('input_adb3bae9c5')).read_bytes()[489664:489696]
            assert bytes(uc.mem_read(21172849, 32)) == expected
            api[21172849] = ('ntdll.dll', 'NtQueryInformationProcess')
            uc.reg_write(UC_X86_REG_ESP, 51371956)
            checkpoint_start = 21172849
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
            print('Resumed verified copied ntdll query through model', flush=True)
        if checkpoint_input != checkpoint:
            for module_name, base in modules.items():
                raw = (Path(_ptp_config.value('input_eef926d3e0')) / module_name).read_bytes()
                module_opt, module_sections, module_size = pe_info(raw)
                export_rva = u32(raw, module_opt + 96)
                if not export_rva:
                    continue

                def disk_rva(rva, length):
                    for va, vs, rp, rs in module_sections:
                        if va <= rva and rva + length <= va + rs:
                            return raw[rp + rva - va:rp + rva - va + length]
                    raise ValueError(hex(rva))
                export_record = disk_rva(export_rva, 40)
                ordinal_base, nfunc, nname, eat, npt, ords = struct.unpack_from('<6I', export_record, 16)
                table = disk_rva(eat, nfunc * 4)
                uc.mem_write(base + eat, table)
                for i in range(nfunc):
                    address = base + u32(table, i * 4)
                    api[address] = (module_name, f'#{i + ordinal_base}')
                    exports[base, i + ordinal_base] = address
                for i in range(nname):
                    symbol = cstr(base + read32(base + npt + i * 4))
                    ordinal = struct.unpack('<H', uc.mem_read(base + ords + i * 2, 2))[0]
                    address = base + u32(table, ordinal * 4)
                    api[address] = (module_name, symbol)
                    exports[base, symbol] = address
            bind_module_imports()
            assert checkpoint_start == 18044941
            uc.reg_write(UC_X86_REG_ESP, 51371980)
            uc.mem_write(51371980, struct.pack('<3I', 21161568, modules['ntdll.dll'], 3704607129))
            checkpoint_start = 17895244
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
            print('Restarted isolated export resolver against authentic read-only DLL export/code data', flush=True)
        if checkpoint_start == 3 and read32(uc.reg_read(UC_X86_REG_ESP)) == 18414412:
            packed_base = 17887252 - 173539328 & 4294967295
            for displacement, symbol in ((174020460, 'RtlAllocateHeap'), (174020464, 'RtlFreeHeap')):
                slot = packed_base + displacement & 4294967295
                assert read32(slot) == 0
                uc.mem_write(slot, struct.pack('<I', exports[modules['ntdll.dll'], symbol]))
            checkpoint_start = exports[modules['ntdll.dll'], 'RtlAllocateHeap']
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
            print('Reconstructed modeled ntdll allocator slots at isolated null-call checkpoint', flush=True)
        if checkpoint_start == 18412223:
            bind_module_imports()
            checkpoint_start = 18412187
            uc.reg_write(UC_X86_REG_EIP, checkpoint_start)
            print('Bound synthetic system DLL imports before continuing import inspection', flush=True)
        if checkpoint_start == 17895377 and uc.reg_read(UC_X86_REG_ESI) == 1274622202:
            assert read32(17894107) == 1274622142
            uc.mem_write(17894107, struct.pack('<I', modules['ntdll.dll']))
            stack = uc.reg_read(UC_X86_REG_ESP)
            assert read32(stack + 36) == 1274622142
            uc.mem_write(stack + 36, struct.pack('<I', modules['ntdll.dll']))
            uc.reg_write(UC_X86_REG_ESI, modules['ntdll.dll'] + 60)
            print('Initialized skipped ntdll module-base discovery with symbolic CPU module', flush=True)
        if checkpoint_input != checkpoint and checkpoint_start == 18001610 and (read32(uc.reg_read(UC_X86_REG_EDI) + 128) != 0):
            uc.mem_write(uc.reg_read(UC_X86_REG_EDI) + 128, b'\x00' * 4)
            print('Released interrupted isolated VM-context lock before re-entered resolver', flush=True)
    if not threads:
        threads.append({'context': uc.context_save(), 'entry': checkpoint_start or 17893979, 'parameter': 0, 'fs0': read32(0), 'done': False, 'waiting': None, 'wake_at': None})
        if checkpoint_start == 18360013:
            initial_parameters = [18256284, 18258973, 18263858, 18266643, 18269714, 18272251, 18275128, 18278118, 18286394]
            initial_parameters += [args[3] for args in json.loads((WORK / 'cpu-thread-arguments.json').read_text())]
            for parameter in initial_parameters:
                make_thread(17890983, parameter)
    uc.hook_add(UC_HOOK_BLOCK, hook, begin=4194304, end=17887251)
    uc.hook_add(UC_HOOK_BLOCK, hook, begin=21484024, end=4294967295)
    uc.hook_add(UC_HOOK_BLOCK, hook, begin=21172849, end=21172849)
    uc.hook_add(UC_HOOK_MEM_INVALID, invalid)
    exception_log = []
    context_registers = {156: UC_X86_REG_EDI, 160: UC_X86_REG_ESI, 164: UC_X86_REG_EBX, 168: UC_X86_REG_EDX, 172: UC_X86_REG_ECX, 176: UC_X86_REG_EAX, 180: UC_X86_REG_EBP, 184: UC_X86_REG_EIP, 192: UC_X86_REG_EFLAGS, 196: UC_X86_REG_ESP}
    start = checkpoint_start or 17893979
    recovered_script = (WORK / 'original-full-exec.dat').is_file()
    continue_native_code = '--until-native-code' in sys.argv
    deadline = time.monotonic() + 50
    for attempt in range(10000):
        try:
            yielded = False
            uc.emu_start(start, 4294967295, timeout=1000000, count=10000000)
            if (attempt % 25 == 0 or failures) and (not recovered_script or not continue_native_code):
                script = bytes(uc.mem_read(7650272, 10082392))
                if hashlib.sha256(script).hexdigest() == 'b96088172d0903ba91a4011d3e559adf49e196a12cfc4ef6a99132af7f175a78':
                    (WORK / 'original-full-exec.dat').write_bytes(script)
                    recovered_script = True
                    if not continue_native_code:
                        break
            if failures:
                break
            threads[current_thread]['context'] = uc.context_save()
            threads[current_thread]['fs0'] = read32(0)
            clock += 1
            runnable = []
            for index, thread in enumerate(threads):
                if thread['done']:
                    continue
                if thread.get('wake_at') is not None and thread['wake_at'] <= clock:
                    if thread.get('waiting') is not None:
                        original_context = uc.context_save()
                        uc.context_restore(thread['context'])
                        uc.reg_write(UC_X86_REG_EAX, 258)
                        thread['context'] = uc.context_save()
                        uc.context_restore(original_context)
                    thread['waiting'] = None
                    thread['wake_at'] = None
                if thread.get('waiting') is None and thread.get('wake_at') is None:
                    runnable.append(index)
            if not runnable:
                deadlines = [thread['wake_at'] for thread in threads if not thread['done'] and thread.get('wake_at') is not None]
                if deadlines:
                    clock = min(deadlines)
                    for index, thread in enumerate(threads):
                        if not thread['done'] and thread.get('wake_at') is not None and (thread['wake_at'] <= clock):
                            thread['wake_at'] = None
                            thread['waiting'] = None
                            runnable.append(index)
                else:
                    failures.append({'all_cpu_contexts_blocked': True})
                    break
            for offset in range(1, len(threads) + 1):
                candidate = (current_thread + offset) % len(threads)
                if candidate in runnable:
                    current_thread = candidate
                    break
            else:
                failures.append({'all_cpu_contexts_returned': True})
                break
            uc.context_restore(threads[current_thread]['context'])
            uc.mem_write(0, struct.pack('<I', threads[current_thread]['fs0']))
            start = uc.reg_read(UC_X86_REG_EIP)
            if attempt % 50 == 0:
                print(f'CPU slice {attempt + 1}, context={current_thread}, PC={start:#x}, contexts={len(threads)}', flush=True)
            if time.monotonic() >= deadline:
                break
        except UcError as error:
            if 'INSN_INVALID' not in str(error):
                failures.append({'cpu_stop': str(error)})
                break
            frame = read32(0)
            handler = read32(frame + 4)
            if not 17887252 <= handler < 21484024:
                failures.append({'invalid_exception_handler': hex(handler), 'frame': hex(frame)})
                break
            context = 50339840
            record = 50343936
            uc.mem_write(context, b'\x00' * 768)
            for off, reg in context_registers.items():
                uc.mem_write(context + off, struct.pack('<I', uc.reg_read(reg)))
            fault = uc.reg_read(UC_X86_REG_EIP)
            uc.mem_write(record, struct.pack('<5I', 3221225501, 0, 0, fault, 0))
            uc.mem_write(50348032, struct.pack('<5I', 36700160, record, frame, context, 0))
            uc.reg_write(UC_X86_REG_ESP, 50348032)
            try:
                uc.emu_start(handler, 36700160, timeout=5000000, count=2000000)
            except Exception as handler_error:
                failures.append({'exception_handler_error': str(handler_error)})
                break
            disposition = uc.reg_read(UC_X86_REG_EAX)
            if disposition != 0:
                failures.append({'exception_not_handled': disposition})
                break
            for off, reg in context_registers.items():
                uc.reg_write(reg, read32(context + off))
            start = uc.reg_read(UC_X86_REG_EIP)
            exception_log.append({'fault': hex(fault), 'handler': hex(handler), 'resumed': hex(start)})
        except Exception as error:
            failures.append({'cpu_stop': str(error)})
            break
    (WORK / 'static-image-progress.bin').write_bytes(bytes(uc.mem_read(4194304, 20971520)))
    threads[current_thread]['context'] = uc.context_save()
    threads[current_thread]['fs0'] = read32(0)
    snapshot = {'memory': [(begin, end - begin + 1, permissions, bytes(uc.mem_read(begin, end - begin + 1))) for begin, end, permissions in uc.mem_regions()], 'context': uc.context_save(), 'api': api, 'exports': exports, 'modules': modules, 'heap': heap, 'clock': clock, 'threads': threads, 'current_thread': current_thread, 'next_thread_stack': next_thread_stack, 'events': events, 'next_event': next_event, 'virtual_imports': virtual_imports, 'virtual_files': virtual_files, 'next_file_handle': next_file_handle}
    with gzip.open(checkpoint, 'wb', compresslevel=1) as stream:
        pickle.dump(snapshot, stream, protocol=5)
    result = {'last_pc': hex(uc.reg_read(UC_X86_REG_EIP)), 'last_instructions': list(last), 'modeled_api_calls': call_log, 'stopping_conditions': failures, 'modeled_api_counts': dict(api_counts), 'modeled_exceptions': exception_log, 'host_api_calls_forwarded': False, 'game_launched': False}
    result['full_script_recovered_and_hash_verified'] = recovered_script
    result['cpu_contexts'] = [{'index': index, 'entry': hex(thread['entry']), 'parameter': hex(thread['parameter']), 'done': thread['done']} for index, thread in enumerate(threads)]
    save(REPORT / 'cpu-resource-unpack-progress.json', result)
    print(json.dumps({key: value for key, value in result.items() if key not in ('modeled_api_calls', 'cpu_contexts')}, ensure_ascii=False, indent=2))
    print('RECENT_API_CALLS', json.dumps(call_log[-5:], ensure_ascii=False))
if __name__ == '__main__':
    main()
