"""Embed the approved Chinese font in the GrimmDC Chinese executable."""
import hashlib
import json
import struct
from pathlib import Path
import pefile
WORK = Path(__file__).resolve().parent
BASE_PAYLOAD = WORK / 'release-stage' / 'payload'
STAGE = WORK / 'embedded-font-overlay-v3-stage'
BASE_EXE_HASH = '2fcc94094524aa384321c5b27e398ca766d6ffc387ff9fecef730329bbbff032'
BASE_FONT = BASE_PAYLOAD / 'fonts' / 'GrimmDC-SourceHanSansSC-Regular.otf'
BASE_FONT_HASH = 'd60e321cb93fd601e4b53ed8a1e3a0d27c539a2ca777910838a3fa9a0a926c46'
FONT_FILE = STAGE / 'GrimmDC-Chinese-Sans-Regular.otf'
FONT_BUILD_REPORT = STAGE / 'font-build.json'
FAMILY = 'GrimmDC Chinese Sans'
LICENSE_HASH = 'fcac737e761ec63dbfbdce11030a1780161920d80315edba9c8beff1c2bac5a2'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def align(value, boundary):
    return (value + boundary - 1) // boundary * boundary

def built_font():
    font = FONT_FILE.read_bytes()
    evidence = json.loads(FONT_BUILD_REPORT.read_text(encoding='utf-8'))
    assert sha(font) == evidence['font_sha256']
    assert evidence['previous_font_sha256'] == BASE_FONT_HASH
    return (font, evidence)

def build(base, font, license_text):
    assert sha(base) == BASE_EXE_HASH
    assert sha(license_text) == LICENSE_HASH
    pe = pefile.PE(data=base)
    opt = pe.OPTIONAL_HEADER
    assert pe.FILE_HEADER.Machine == 332 and opt.Magic == 267
    assert pe.FILE_HEADER.Characteristics & 1
    assert not opt.DATA_DIRECTORY[5].VirtualAddress and (not opt.DllCharacteristics & 64)
    assert pe.get_overlay() is None
    patched = bytearray(base)
    imports = pe.DIRECTORY_ENTRY_IMPORT
    gdi = next((item for item in imports if item.dll.lower() == b'gdi32.dll'))
    directory = opt.DATA_DIRECTORY[1]
    idata = pe.get_section_by_rva(directory.VirtualAddress)
    assert idata.Name.rstrip(b' ') == b'.idata' and idata.Characteristics & 2147483648
    descriptor = imports[-1].struct.get_file_offset() + 20
    assert patched[descriptor:descriptor + 40] == bytes(40)
    thunk_rva = align(directory.VirtualAddress + directory.Size, 4)
    thunk = pe.get_offset_from_rva(thunk_rva)
    import_name = b'\x00\x00AddFontMemResourceEx\x00'
    assert thunk + 16 + len(import_name) <= idata.PointerToRawData + idata.SizeOfRawData
    assert patched[thunk:thunk + 16 + len(import_name)] == bytes(16 + len(import_name))
    struct.pack_into('<IIII', patched, thunk, thunk_rva + 16, 0, thunk_rva + 16, 0)
    patched[thunk + 16:thunk + 16 + len(import_name)] = import_name
    struct.pack_into('<IIIII', patched, descriptor, thunk_rva, 0, 0, gdi.struct.Name, thunk_rva + 8)
    struct.pack_into('<I', patched, directory.get_field_absolute_offset('Size'), thunk_rva + 16 + len(import_name) - directory.VirtualAddress)
    code_rva = align(opt.SizeOfImage, opt.SectionAlignment)
    data_rva = code_rva + opt.SectionAlignment
    code = bytearray(b'\x9c`')
    code += b'j\x00\x89\xe0Pj\x00'
    code += b'h' + struct.pack('<I', len(font))
    code += b'h' + struct.pack('<I', opt.ImageBase + data_rva)
    code += b'\xff\x15' + struct.pack('<I', opt.ImageBase + thunk_rva + 8)
    code += b'\x83\xc4\x04a\x9d\xe9'
    code += struct.pack('<i', opt.AddressOfEntryPoint - (code_rva + len(code) + 4))
    data = font + b'\x00' + license_text
    assert len(code) <= opt.SectionAlignment
    assert len(patched) % opt.FileAlignment == 0
    header = pe.sections[-1].get_file_offset() + 40
    assert header + 80 <= opt.SizeOfHeaders and patched[header:header + 80] == bytes(80)
    sections = ((b'.fntcode', code_rva, code, 1610612768), (b'.fntdata', data_rva, data, 1073741888))
    for index, (name, rva, section, flags) in enumerate(sections):
        raw_size = align(len(section), opt.FileAlignment)
        struct.pack_into('<8sIIIIIIHHI', patched, header + 40 * index, name, len(section), rva, raw_size, len(patched), 0, 0, 0, 0, flags)
        patched.extend(section)
        patched.extend(bytes(raw_size - len(section)))
    struct.pack_into('<H', patched, pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'), pe.FILE_HEADER.NumberOfSections + 2)
    fields = {'SizeOfCode': opt.SizeOfCode + align(len(code), opt.FileAlignment), 'SizeOfInitializedData': opt.SizeOfInitializedData + align(len(data), opt.FileAlignment), 'AddressOfEntryPoint': code_rva, 'SizeOfImage': align(data_rva + len(data), opt.SectionAlignment), 'CheckSum': 0}
    for field, value in fields.items():
        struct.pack_into('<I', patched, opt.get_field_absolute_offset(field), value)
    checksum = pefile.PE(data=bytes(patched)).generate_checksum()
    struct.pack_into('<I', patched, opt.get_field_absolute_offset('CheckSum'), checksum)
    return bytes(patched)
if __name__ == '__main__':
    font, _ = built_font()
    result = build((BASE_PAYLOAD / 'grimmDC.exe').read_bytes(), font, (BASE_PAYLOAD / 'fonts' / 'OFL-1.1.txt').read_bytes())
    with (STAGE / 'grimmDC.exe').open('xb') as output:
        output.write(result)
    print(sha(result))
