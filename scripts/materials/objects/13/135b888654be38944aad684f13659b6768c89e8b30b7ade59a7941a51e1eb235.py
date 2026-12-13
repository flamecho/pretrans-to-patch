"""Replay the saved CPU-only initialization with a proposed resource relocation."""
import hashlib
import json
import struct
import sys
from pathlib import Path
import pefile
WORK = Path(__file__).resolve().parent
STAGE = WORK / 'script-overlay-v4-probe'
V3 = WORK / 'embedded-font-overlay-v3-stage' / 'grimmDC.exe'
SCRIPT = WORK / 'patch-payload/main_script/translated-full-exec.dat'
V3_HASH = '14f296deb0581e181b1cebe0ad985480b7e53ab3e3a67b4bf2f83b1b1a34ff0b'
SCRIPT_HASH = '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'
BASE = 4194304

def sha(data):
    return hashlib.sha256(data).hexdigest()

def align(value, boundary):
    return (value + boundary - 1) // boundary * boundary

def resource_leaf(pe, name):
    resource_type, = [item for item in pe.DIRECTORY_ENTRY_RESOURCE.entries if str(item.name) == 'EXEC']
    resource_name, = [item for item in resource_type.directory.entries if str(item.name) == name]
    language, = resource_name.directory.entries
    assert language.id == 0
    return language.data.struct

def build():
    original = V3.read_bytes()
    script = SCRIPT.read_bytes()
    assert sha(original) == V3_HASH and sha(script) == SCRIPT_HASH
    pe = pefile.PE(data=original)
    opt = pe.OPTIONAL_HEADER
    leaf = resource_leaf(pe, 'EXE0')
    assert (leaf.OffsetToData, leaf.Size, leaf.get_file_offset()) == (3455968, 10082392, 796336)
    result = bytearray(original)
    assert result[797058] == 48
    result[797058] = 67
    rva = align(opt.SizeOfImage, opt.SectionAlignment)
    assert len(result) % opt.FileAlignment == 0
    header = pe.sections[-1].get_file_offset() + 40
    assert result[header:header + 40] == bytes(40)
    raw_size = align(len(script), opt.FileAlignment)
    struct.pack_into('<8sIIIIIIHHI', result, header, b'.zhtext', len(script), rva, raw_size, len(result), 0, 0, 0, 0, 1073741888)
    result.extend(script)
    result.extend(bytes(raw_size - len(script)))
    struct.pack_into('<II', result, leaf.get_file_offset(), rva, len(script))
    struct.pack_into('<H', result, pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'), pe.FILE_HEADER.NumberOfSections + 1)
    for field, value in {'SizeOfInitializedData': opt.SizeOfInitializedData + raw_size, 'SizeOfImage': align(rva + len(script), opt.SectionAlignment), 'CheckSum': 0}.items():
        struct.pack_into('<I', result, opt.get_field_absolute_offset(field), value)
    checksum = pefile.PE(data=bytes(result), fast_load=True).generate_checksum()
    struct.pack_into('<I', result, opt.get_field_absolute_offset('CheckSum'), checksum)
    check = pefile.PE(data=bytes(result))
    entry = resource_leaf(check, 'EXEC')
    assert sha(check.get_data(entry.OffsetToData, entry.Size)) == SCRIPT_HASH
    return bytes(result)

def overlay(uc, data, read32):
    pe = pefile.PE(data=data)
    before = uc.mem_read(BASE + 3454640, 16)
    assert struct.unpack_from('<II', before) == (3455968, 10082392)
    leaf = resource_leaf(pe, 'EXEC')
    uc.mem_write(BASE + 3454640, struct.pack('<II', leaf.OffsetToData, leaf.Size))
    for section in pe.sections[7:]:
        uc.mem_write(BASE + section.VirtualAddress, bytes(section.get_data()))
    return {'record_rva': 3454640, 'target_rva': leaf.OffsetToData, 'size': leaf.Size}

def readback(uc, mutation):
    record = uc.mem_read(BASE + mutation['record_rva'], 16)
    rva, size = struct.unpack_from('<II', record)
    return {'record_hex': record.hex(), 'payload_rva': rva, 'payload_size': size, 'payload_sha256': sha(uc.mem_read(BASE + rva, size)), 'mapped_image_size_field': struct.unpack('<I', uc.mem_read(BASE + 156, 4))[0]}

def replay(candidate):
    import gzip
    from unicorn import UC_HOOK_MEM_WRITE
    parent = WORK / 'cpu_unpack_analysis.py'
    source = parent.read_text(encoding='utf-8')
    replacements = {"checkpoint = WORK / 'cpu-analysis-checkpoint-native-exports-v4.pkl.gz'": "checkpoint = STAGE / 'unused-checkpoint.pkl.gz'", "checkpoint_input = checkpoint if checkpoint.exists() else WORK / 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'": "checkpoint_input = WORK / 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'", 'checkpoint_start = uc.reg_read(UC_X86_REG_EIP)': "checkpoint_start = uc.reg_read(UC_X86_REG_EIP)\n        mutation = overlay(uc, CANDIDATE, read32)\n        writes = []\n        def watch(machine, access, address, size, value, context):\n            if len(writes) < 100:\n                writes.append({'pc': hex(machine.reg_read(UC_X86_REG_EIP)),\n                               'address': hex(address), 'size': size, 'value': hex(value)})\n        uc.hook_add(UC_HOOK_MEM_WRITE, watch, begin=0x74b6b0, end=0x74b6bf)", 'deadline = time.monotonic() + 50': 'deadline = time.monotonic() + 95'}
    for before, after in replacements.items():
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    source = source.split("    (WORK / 'static-image-progress.bin').write_bytes", 1)[0] + "\n    result = {'last_pc': hex(uc.reg_read(UC_X86_REG_EIP)), 'stopping_conditions': failures,\n              'resource_record_writes': writes, 'proposed': mutation, 'resource': readback(uc, mutation)}\n    (STAGE / 'replay.json').write_text(json.dumps(result, indent=2), encoding='utf-8')\n    print(json.dumps(result, indent=2), flush=True)\n"
    namespace = {'__file__': str(parent), 'STAGE': STAGE, 'CANDIDATE': candidate, 'overlay': overlay, 'readback': readback, 'UC_HOOK_MEM_WRITE': UC_HOOK_MEM_WRITE}
    sys.argv.append('--until-native-code')
    exec(compile(source, str(parent), 'exec'), namespace)
    namespace['main']()
if __name__ == '__main__':
    sys.path.insert(0, str(WORK / '_embedded_font_verification_deps'))
    STAGE.mkdir(exist_ok=True)
    candidate = build()
    path = STAGE / 'grimmDC.exe'
    if not path.exists():
        path.write_bytes(candidate)
    assert path.read_bytes() == candidate
    if '--build-only' not in sys.argv:
        replay(candidate)
