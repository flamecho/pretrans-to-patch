from __future__ import annotations
import _ptp_source_config_2defc25e90 as _ptp_config
import hashlib
import json
import struct
import sys
from pathlib import Path
import pefile
WORK = Path(_ptp_config.value('input_c30791f06a'))
SOURCE_EXE = WORK / 'release-stage' / 'payload' / 'grimmDC.exe'
OUT = WORK / 'direct-copy-stage' / 'payload' / 'grimmDC.exe'
EXPECTED_SOURCE = '2fcc94094524aa384321c5b27e398ca766d6ffc387ff9fecef730329bbbff032'
FONT_RELATIVE = 'fonts\\GrimmDC-Chinese\\GrimmDC-SourceHanSansSC-Regular.otf'

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def align(value: int, amount: int) -> int:
    return value + amount - 1 & ~(amount - 1)

class X86:

    def __init__(self):
        self.code = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple[int, str]] = []

    def emit(self, *values: int):
        self.code.extend(values)

    def u32(self, value: int):
        self.code.extend(struct.pack('<I', value & 4294967295))

    def label(self, name: str):
        assert name not in self.labels
        self.labels[name] = len(self.code)

    def rel32(self, opcode: tuple[int, ...], label: str):
        self.emit(*opcode)
        pos = len(self.code)
        self.u32(0)
        self.fixups.append((pos, label))

    def finish(self) -> bytes:
        for pos, label in self.fixups:
            target = self.labels[label]
            rel = target - (pos + 4)
            struct.pack_into('<i', self.code, pos, rel)
        return bytes(self.code)

def emit_stub(base: int, new_rva: int, suffix_off: int, getmod_iat_off: int, addfont_iat_off: int, original_entry: int) -> bytes:
    a = X86()
    a.emit(156, 96)
    a.emit(129, 236)
    a.u32(528)
    a.emit(137, 227)
    a.emit(104)
    a.u32(260)
    a.emit(83, 106, 0)
    a.emit(255, 21)
    a.u32(base + new_rva + getmod_iat_off)
    a.emit(133, 192)
    a.rel32((15, 132), 'restore')
    a.emit(137, 193)
    a.emit(141, 60, 75)
    a.label('scan')
    a.emit(57, 223)
    a.rel32((15, 134), 'restore')
    a.emit(131, 239, 2)
    a.emit(102, 131, 63, 92)
    a.rel32((15, 133), 'scan')
    a.emit(131, 199, 2)
    a.emit(190)
    a.u32(base + new_rva + suffix_off)
    a.label('append')
    a.emit(102, 173, 102, 171)
    a.emit(102, 133, 192)
    a.rel32((15, 133), 'append')
    a.emit(106, 0, 106, 16, 83)
    a.emit(255, 21)
    a.u32(base + new_rva + addfont_iat_off)
    a.label('restore')
    a.emit(129, 196)
    a.u32(528)
    a.emit(97, 157)
    a.emit(233)
    jump_disp = len(a.code)
    a.u32(0)
    code = bytearray(a.finish())
    next_va = base + new_rva + len(code)
    struct.pack_into('<i', code, jump_disp, base + original_entry - next_va)
    return bytes(code)

def build(raw: bytes):
    assert sha(raw) == EXPECTED_SOURCE, sha(raw)
    pe = pefile.PE(data=raw, fast_load=False)
    assert pe.FILE_HEADER.Machine == 332
    assert pe.OPTIONAL_HEADER.Magic == 267
    assert pe.OPTIONAL_HEADER.ImageBase == 4194304
    assert len(pe.sections) == 7
    assert pe.OPTIONAL_HEADER.AddressOfEntryPoint == 794579
    assert pe.OPTIONAL_HEADER.SizeOfHeaders == 4096
    sections = pe.sections
    file_align = pe.OPTIONAL_HEADER.FileAlignment
    section_align = pe.OPTIONAL_HEADER.SectionAlignment
    base = pe.OPTIONAL_HEADER.ImageBase
    original_entry = pe.OPTIONAL_HEADER.AddressOfEntryPoint
    new_rva = align(max((s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData) for s in sections)), section_align)
    new_raw = align(len(raw), file_align)
    assert new_raw == len(raw), (new_raw, len(raw))
    section_header = sections[-1].get_file_offset() + 40
    assert section_header + 40 <= pe.OPTIONAL_HEADER.SizeOfHeaders
    import_dir = pe.OPTIONAL_HEADER.DATA_DIRECTORY[1]
    import_table_file = pe.get_offset_from_rva(import_dir.VirtualAddress)
    pos = import_table_file
    while pos + 20 <= len(raw) and raw[pos:pos + 20] != bytes(20):
        pos += 20
    assert raw[pos:pos + 60] == bytes(60), raw[pos:pos + 60].hex()
    assert pos + 60 <= pe.sections[3].PointerToRawData + pe.sections[3].SizeOfRawData
    new_desc_rva = pe.get_rva_from_offset(pos)
    assert new_desc_rva == import_dir.VirtualAddress + (pos - import_table_file)
    suffix = (FONT_RELATIVE + '\x00').encode('utf-16le')
    rough = emit_stub(base, new_rva, 0, 0, 0, original_entry)
    suffix_off = align(len(rough), 2)
    kernel_dll_off = suffix_off + len(suffix)
    kernel_dll = b'kernel32.dll\x00'
    gdi_dll_off = kernel_dll_off + len(kernel_dll)
    gdi_dll = b'gdi32.dll\x00'
    getmod_byname_off = align(gdi_dll_off + len(gdi_dll), 2)
    getmod_byname = b'\x00\x00GetModuleFileNameW\x00'
    addfont_byname_off = getmod_byname_off + len(getmod_byname)
    addfont_byname = b'\x00\x00AddFontResourceExW\x00'
    kernel_thunk_off = align(addfont_byname_off + len(addfont_byname), 4)
    gdi_thunk_off = kernel_thunk_off + 8
    getmod_iat = kernel_thunk_off
    addfont_iat = gdi_thunk_off
    code = emit_stub(base, new_rva, suffix_off, getmod_iat, addfont_iat, original_entry)
    assert len(code) == len(rough)
    section_data = bytearray(code)
    section_data.extend(bytes(suffix_off - len(section_data)))
    section_data.extend(suffix)
    section_data.extend(kernel_dll)
    section_data.extend(gdi_dll)
    section_data.extend(bytes(getmod_byname_off - len(section_data)))
    section_data.extend(getmod_byname)
    section_data.extend(addfont_byname)
    section_data.extend(bytes(kernel_thunk_off - len(section_data)))
    section_data.extend(struct.pack('<II', new_rva + getmod_byname_off, 0))
    section_data.extend(struct.pack('<II', new_rva + addfont_byname_off, 0))
    virtual_size = len(section_data)
    raw_size = align(virtual_size, file_align)
    section_data.extend(bytes(raw_size - len(section_data)))
    patched = bytearray(raw)
    patched.extend(bytes(new_raw - len(patched)))
    patched.extend(section_data)
    struct.pack_into('<IIIII', patched, pos, new_rva + kernel_thunk_off, 0, 0, new_rva + kernel_dll_off, new_rva + kernel_thunk_off)
    struct.pack_into('<IIIII', patched, pos + 20, new_rva + gdi_thunk_off, 0, 0, new_rva + gdi_dll_off, new_rva + gdi_thunk_off)
    pe_off = struct.unpack_from('<I', patched, 60)[0]
    opt_off = pe_off + 24
    filehdr_off = pe_off + 4
    struct.pack_into('<H', patched, filehdr_off + 2, len(sections) + 1)
    struct.pack_into('<I', patched, opt_off + 16, new_rva)
    struct.pack_into('<I', patched, opt_off + 56, align(new_rva + virtual_size, section_align))
    struct.pack_into('<I', patched, opt_off + 64, 0)
    import_size_off = opt_off + 96 + 8 + 4
    old_import_size = struct.unpack_from('<I', patched, import_size_off)[0]
    struct.pack_into('<I', patched, import_size_off, max(old_import_size, pos + 60 - import_table_file))
    struct.pack_into('<8sIIIIIIHHI', patched, section_header, b'.fontldr', virtual_size, new_rva, raw_size, new_raw, 0, 0, 0, 0, 3758096416)
    result = bytes(patched)
    parsed = pefile.PE(data=result, fast_load=False)
    checksum = parsed.generate_checksum()
    struct.pack_into('<I', patched, opt_off + 64, checksum)
    result = bytes(patched)
    check = pefile.PE(data=result, fast_load=False)
    imps = {(d.dll.decode('ascii').lower(), tuple((i.name.decode('ascii') for i in d.imports if i.name))) for d in check.DIRECTORY_ENTRY_IMPORT}
    assert ('kernel32.dll', ('GetModuleFileNameW',)) in imps, imps
    assert ('gdi32.dll', ('AddFontResourceExW',)) in imps, imps
    assert check.OPTIONAL_HEADER.AddressOfEntryPoint == new_rva
    assert check.sections[-1].Name.rstrip(b'\x00') == b'.fontldr'
    assert check.sections[-1].Characteristics & 536870912
    assert check.sections[-1].Characteristics & 2147483648
    assert check.OPTIONAL_HEADER.CheckSum == check.generate_checksum()
    report = {'source_sha256': sha(raw), 'patched_sha256': sha(result), 'source_bytes': len(raw), 'patched_bytes': len(result), 'old_entry_rva': hex(original_entry), 'new_entry_rva': hex(new_rva), 'added_section': {'name': '.fontldr', 'rva': hex(new_rva), 'virtual_size': virtual_size, 'raw_offset': hex(new_raw), 'raw_size': raw_size, 'flags': 'RWE'}, 'font_relative_path': FONT_RELATIVE, 'font_flag': 'FR_PRIVATE (0x10)', 'private_font_import': 'gdi32.dll!AddFontResourceExW', 'module_path_import': 'kernel32.dll!GetModuleFileNameW', 'import_descriptors_added': 2, 'compile_check': 'PE header/section/import/checksum readback passed'}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(result)
    return (report, code, suffix, {'new_rva': new_rva, 'new_raw': new_raw, 'virtual_size': virtual_size, 'import_file': pos, 'import_rva': new_desc_rva, 'getmod_iat_va': base + getmod_iat, 'addfont_iat_va': base + addfont_iat, 'suffix_va': base + new_rva + suffix_off, 'original_entry_va': base + original_entry, 'base': base, 'image_size': check.OPTIONAL_HEADER.SizeOfImage})
if __name__ == '__main__':
    data = SOURCE_EXE.read_bytes()
    report, code, suffix, emu = build(data)
    print(json.dumps(report, ensure_ascii=False, indent=2))
