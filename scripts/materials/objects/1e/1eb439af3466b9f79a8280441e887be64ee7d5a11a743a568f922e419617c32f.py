"""Read-only snapshot of the already-running Grimm process and live resources."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import sys
from datetime import datetime, timezone, timedelta
PROCESS_QUERY_INFORMATION = 1024
PROCESS_VM_READ = 16
MEM_COMMIT = 4096
PAGE_NOACCESS = 1
PAGE_GUARD = 256
MF_BYPOSITION = 1024
WORK = Path(_ptp_config.value('input_ee802ef58d'))
REPORT = Path(_ptp_config.value('input_fb9e1ba318'))
sys.path.insert(0, str(WORK / '_embedded_font_verification_deps'))
import pefile
kernel = C.WinDLL('kernel32', use_last_error=True)
OpenProcess = kernel.OpenProcess
OpenProcess.argtypes = [C.c_ulong, C.c_int, C.c_ulong]
OpenProcess.restype = C.c_void_p
ReadProcessMemory = kernel.ReadProcessMemory
ReadProcessMemory.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
ReadProcessMemory.restype = C.c_int
CloseHandle = kernel.CloseHandle
CloseHandle.argtypes = [C.c_void_p]
CloseHandle.restype = C.c_int
VirtualQueryEx = kernel.VirtualQueryEx

class MemoryBasicInformation(C.Structure):
    _fields_ = [('BaseAddress', C.c_void_p), ('AllocationBase', C.c_void_p), ('AllocationProtect', C.c_ulong), ('PartitionId', C.c_ushort), ('RegionSize', C.c_size_t), ('State', C.c_ulong), ('Protect', C.c_ulong), ('Type', C.c_ulong)]
VirtualQueryEx.argtypes = [C.c_void_p, C.c_void_p, C.POINTER(MemoryBasicInformation), C.c_size_t]
VirtualQueryEx.restype = C.c_size_t
user = C.WinDLL('user32', use_last_error=True)
EnumWindows = user.EnumWindows
GetWindowThreadProcessId = user.GetWindowThreadProcessId
GetWindowTextW = user.GetWindowTextW
GetWindowTextLengthW = user.GetWindowTextLengthW
IsWindowVisible = user.IsWindowVisible
GetMenu = user.GetMenu
GetMenuItemCount = user.GetMenuItemCount
GetMenuStringW = user.GetMenuStringW
GetSubMenu = user.GetSubMenu
WINDOW_CALLBACK = C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)
EnumWindows.argtypes, EnumWindows.restype = ([WINDOW_CALLBACK, C.c_void_p], C.c_int)
GetWindowThreadProcessId.argtypes = [C.c_void_p, C.POINTER(C.c_ulong)]
GetWindowThreadProcessId.restype = C.c_ulong
GetWindowTextW.argtypes, GetWindowTextW.restype = ([C.c_void_p, C.c_wchar_p, C.c_int], C.c_int)
GetWindowTextLengthW.argtypes, GetWindowTextLengthW.restype = ([C.c_void_p], C.c_int)
IsWindowVisible.argtypes, IsWindowVisible.restype = ([C.c_void_p], C.c_int)
GetMenu.argtypes, GetMenu.restype = ([C.c_void_p], C.c_void_p)

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def read_memory(handle, address: int, size: int) -> bytes:
    if size < 0 or size > 64 * 1024 * 1024:
        raise ValueError(('unsafe read size', size))
    buffer = C.create_string_buffer(size)
    actual = C.c_size_t()
    ok = ReadProcessMemory(handle, C.c_void_p(address), buffer, size, C.byref(actual))
    if not ok or actual.value != size:
        raise OSError(C.get_last_error(), 'ReadProcessMemory', hex(address), size, actual.value)
    return buffer.raw[:size]

def decode_resource_name(handle, root_address: int, encoded: int):
    if not encoded & 2147483648:
        return (encoded, None)
    relative = encoded & 2147483647
    length_raw = read_memory(handle, root_address + relative, 2)
    length, = struct.unpack('<H', length_raw)
    value = read_memory(handle, root_address + relative + 2, length * 2).decode('utf-16-le')
    return (value, relative)

def directory_entries(handle, root_address: int, relative: int):
    address = root_address + relative
    directory = read_memory(handle, address, 16)
    named, numeric = struct.unpack_from('<HH', directory, 12)
    entries = []
    for index in range(named + numeric):
        name_value, data_value = struct.unpack('<II', read_memory(handle, address + 16 + index * 8, 8))
        name, name_relative = decode_resource_name(handle, root_address, name_value)
        entries.append({'name': name, 'name_relative': name_relative, 'is_directory': bool(data_value & 2147483648), 'relative': data_value & 2147483647})
    return entries

def find_resource(handle, root_address: int, root_rva: int, path):
    entries = directory_entries(handle, root_address, 0)
    current = None
    for depth, wanted in enumerate(path):
        current, = [entry for entry in entries if entry['name'] == wanted]
        if depth + 1 < len(path):
            assert current['is_directory']
            entries = directory_entries(handle, root_address, current['relative'])
    assert current is not None and (not current['is_directory'])
    data_entry = read_memory(handle, root_address + current['relative'], 16)
    data_rva, size, codepage, reserved = struct.unpack('<4I', data_entry)
    return {'path': list(path), 'data_rva': data_rva, 'size': size, 'codepage': codepage, 'reserved': reserved, 'bytes': read_memory(handle, image_base + data_rva, size)}

def find_disk_resource(pe: pefile.PE, path):
    entries = pe.DIRECTORY_ENTRY_RESOURCE.entries
    for depth, wanted in enumerate(path):
        if isinstance(wanted, int):
            current, = [entry for entry in entries if entry.id == wanted]
        else:
            current, = [entry for entry in entries if str(entry.name) == wanted]
        if depth + 1 < len(path):
            assert current.struct.DataIsDirectory
            entries = current.directory.entries
    leaf = current.data.struct
    data = pe.get_data(leaf.OffsetToData, leaf.Size)
    return {'path': list(path), 'data_rva': leaf.OffsetToData, 'size': leaf.Size, 'codepage': leaf.CodePage, 'sha256': sha(data), 'bytes': data}
image_base = 4194304

def menu_from_window(hwnd):
    menu = GetMenu(hwnd)
    if not menu:
        return None
    GetMenuItemCount.argtypes, GetMenuItemCount.restype = ([C.c_void_p], C.c_int)
    GetMenuStringW.argtypes = [C.c_void_p, C.c_uint, C.c_wchar_p, C.c_int, C.c_uint]
    GetMenuStringW.restype = C.c_int
    GetSubMenu.argtypes, GetSubMenu.restype = ([C.c_void_p, C.c_int], C.c_void_p)

    def walk(handle):
        items = []
        for index in range(max(0, GetMenuItemCount(handle))):
            text = C.create_unicode_buffer(512)
            length = GetMenuStringW(handle, index, text, len(text), MF_BYPOSITION)
            child = GetSubMenu(handle, index)
            items.append({'text': text.value, 'length': length, 'submenu': walk(child) if child else []})
        return items
    return walk(menu)

def visible_windows(pid: int):
    windows = []

    def callback(hwnd, unused):
        del unused
        process_id = C.c_ulong()
        GetWindowThreadProcessId(hwnd, C.byref(process_id))
        if process_id.value != pid or not IsWindowVisible(hwnd):
            return 1
        length = GetWindowTextLengthW(hwnd)
        title = C.create_unicode_buffer(max(2, length + 2))
        GetWindowTextW(hwnd, title, len(title))
        windows.append({'hwnd': hex(int(hwnd)), 'title': title.value, 'menu': menu_from_window(hwnd)})
        return 1
    EnumWindows(WINDOW_CALLBACK(callback), 0)
    return windows

def search_module_memory(handle, start: int, size: int, patterns: dict[str, bytes]):
    limit = start + size
    cursor = start
    matches = {name: [] for name in patterns}
    overlap = max((len(pattern) for pattern in patterns.values()), default=1) - 1
    readable = {2, 4, 8, 32, 64, 128}
    while cursor < limit:
        info = MemoryBasicInformation()
        result = VirtualQueryEx(handle, C.c_void_p(cursor), C.byref(info), C.sizeof(info))
        if not result:
            break
        region_base = int(info.BaseAddress or 0)
        region_end = region_base + int(info.RegionSize)
        begin = max(cursor, region_base, start)
        end = min(region_end, limit)
        if end <= begin:
            cursor += 4096
            continue
        base_protect = int(info.Protect) & 255
        if int(info.State) == MEM_COMMIT and base_protect in readable and (not int(info.Protect) & PAGE_GUARD):
            position = begin
            carry = b''
            while position < end:
                length = min(4 * 1024 * 1024, end - position)
                block = read_memory(handle, position, length)
                joined = carry + block
                joined_base = position - len(carry)
                for name, pattern in patterns.items():
                    offset = joined.find(pattern)
                    while offset >= 0:
                        found = joined_base + offset
                        if begin <= found < end and (not matches[name] or found != matches[name][-1]):
                            matches[name].append(found)
                        offset = joined.find(pattern, offset + 1)
                carry = joined[-overlap:] if overlap else b''
                position += length
        cursor = end
    return {name: [hex(address) for address in addresses] for name, addresses in matches.items()}

def main(pid: int) -> dict:
    global image_base
    handle = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, 0, pid)
    if not handle:
        raise OSError(C.get_last_error(), 'OpenProcess', pid)
    try:
        base_bytes = read_memory(handle, image_base, 4096)
        assert base_bytes[:2] == b'MZ'
        pe_offset, = struct.unpack_from('<I', base_bytes, 60)
        assert base_bytes[pe_offset:pe_offset + 4] == b'PE\x00\x00'
        optional = pe_offset + 24
        magic, = struct.unpack_from('<H', base_bytes, optional)
        assert magic == 267
        size_of_image, = struct.unpack_from('<I', base_bytes, optional + 56)
        resource_rva, resource_size = struct.unpack_from('<II', base_bytes, optional + 96 + 16)
        root_address = image_base + resource_rva
        disk_exe = Path(_ptp_config.value('input_bc42d59e05')) / "[PC-CN]絶対迷宮グリム\u3000～七つの鍵と楽園の乙女～\u3000Director's Cut版" / 'grimmDC.exe'
        disk_pe = pefile.PE(data=disk_exe.read_bytes(), fast_load=False)
        result = {'pid': pid, 'image_base': hex(image_base), 'size_of_image': size_of_image, 'resource_directory': {'rva': hex(resource_rva), 'size': resource_size}, 'loaded_module_disk_path': str(disk_exe), 'disk_exe_sha256': sha(disk_exe.read_bytes()), 'runtime_tested_by_agent': False}
        exec_resource = find_resource(handle, root_address, resource_rva, ['EXEC', 'EXEC', 0])
        disk_exec = find_disk_resource(disk_pe, ['EXEC', 'EXEC', 0])
        mapped_exec_at_disk_pointer = read_memory(handle, image_base + disk_exec['data_rva'], disk_exec['size'])
        result['memory_exec_resource'] = {key: value for key, value in exec_resource.items() if key != 'bytes'}
        result['memory_exec_resource']['sha256'] = sha(exec_resource['bytes'])
        result['memory_exec_resource']['matches_translated_script'] = sha(exec_resource['bytes']) == '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'
        result['disk_v5_exec_resource'] = {key: value for key, value in disk_exec.items() if key != 'bytes'}
        result['mapped_bytes_at_disk_v5_exec_pointer'] = {'sha256': sha(mapped_exec_at_disk_pointer), 'matches_translated_script': sha(mapped_exec_at_disk_pointer) == '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'}
        result['resource_directory_comparison'] = {'disk_v5_data_rva': hex(disk_exec['data_rva']), 'live_process_data_rva': hex(exec_resource['data_rva']), 'disk_v5_size': disk_exec['size'], 'live_process_size': exec_resource['size'], 'active_memory_entry_matches_disk_v5': disk_exec['data_rva'] == exec_resource['data_rva'] and disk_exec['size'] == exec_resource['size']}
        sys.path.insert(0, _ptp_config.value('input_dca4fc5db9'))
        import mysteria_pc_text as malie
        parsed = malie.parse_exec(exec_resource['bytes'])
        first_offset, first_size = parsed['indices'][0]
        first_raw = parsed['strings'][first_offset:first_offset + first_size].decode('utf-16-le')
        first_body, first_controls = malie.decode(first_raw, '亨利艾塔')
        result['memory_first_dialogue'] = {'body': first_body, 'controls': dict(first_controls)}
        app_menu = find_resource(handle, root_address, resource_rva, [4, 'APP', 1041])
        disk_app = find_disk_resource(disk_pe, [4, 'APP', 1041])
        mapped_app_at_disk_pointer = read_memory(handle, image_base + disk_app['data_rva'], disk_app['size'])
        app_menu_blob = app_menu['bytes']
        result['memory_APP_menu'] = {key: value for key, value in app_menu.items() if key != 'bytes'}
        result['memory_APP_menu']['sha256'] = sha(app_menu_blob)
        result['memory_APP_menu']['matches_v5_translated_resource'] = sha(app_menu_blob) == '6bd064fd8eae920ea1c8adcb75e8290866decdaea9744dbd97990530785dc2e5'
        result['disk_v5_APP_menu'] = {key: value for key, value in disk_app.items() if key != 'bytes'}
        result['mapped_bytes_at_disk_v5_APP_pointer'] = {'sha256': sha(mapped_app_at_disk_pointer), 'matches_translated_menu': sha(mapped_app_at_disk_pointer) == '6bd064fd8eae920ea1c8adcb75e8290866decdaea9744dbd97990530785dc2e5'}
        result['live_windows'] = visible_windows(pid)
        source = '太陽が笑って、月が眠る。そんなおとぎ話みたいな世界。'
        target = '太陽微笑，月亮安眠。那是一个宛如童话般的世界'
        result['mapped_image_text_search'] = search_module_memory(handle, image_base, size_of_image, {'japanese_first_dialogue': source.encode('utf-16-le'), 'translated_first_dialogue': target.encode('utf-16-le'), 'translated_script_prefix': exec_resource['bytes'][:256]})
        result['memory_read_only'] = True
        result['process_closed_or_changed'] = False
        stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d-%H%M%S')
        path = REPORT / f'live-memory-readonly-{pid}-{stamp}.json'
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        result['report'] = str(path)
        return result
    finally:
        CloseHandle(handle)
if __name__ == '__main__':
    print(json.dumps(main(int(sys.argv[1])), ensure_ascii=False, indent=2))
