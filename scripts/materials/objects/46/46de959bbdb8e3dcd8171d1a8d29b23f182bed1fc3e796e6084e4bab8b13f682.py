"""Check the embedded font, GDI selection, and x86 handoff without running the game."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
import ctypes as C
import json
import struct
import sys
import unicodedata
from io import BytesIO
from pathlib import Path
from build_embedded_font_exe import BASE_PAYLOAD, FAMILY, LICENSE_HASH, STAGE, WORK, built_font, sha
sys.path.insert(0, str(WORK / '_embedded_font_verification_deps'))
import pefile
from fontTools.ttLib import TTFont
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_EDX, UC_X86_REG_EFLAGS, UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP
REPORT = WORK.parent / '解析报告' / 'GrimmDC_PC_汉化_20261206'
EXEC_HASH = '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'

def import_names(pe):
    return [(item.dll.lower(), [entry.name for entry in item.imports]) for item in pe.DIRECTORY_ENTRY_IMPORT]

def verify_pe(raw):
    source = pefile.PE(str(BASE_PAYLOAD / 'grimmDC.exe'))
    candidate = pefile.PE(data=raw)
    assert candidate.verify_checksum()
    assert import_names(candidate) == import_names(source) + [(b'gdi32.dll', [b'AddFontMemResourceEx'])]
    for original, current in zip(source.sections, candidate.sections[:len(source.sections)]):
        assert original.__pack__() == current.__pack__()
        if original.Name.rstrip(b' ') != b'.idata':
            assert original.get_data() == current.get_data()
    code, data = candidate.sections[-2:]
    assert code.Name.rstrip(b'\x00') == b'.fntcode' and code.Characteristics == 1610612768
    assert data.Name.rstrip(b'\x00') == b'.fntdata' and data.Characteristics == 1073741888
    assert candidate.OPTIONAL_HEADER.AddressOfEntryPoint == code.VirtualAddress
    expected_font, _ = built_font()
    font_size = len(expected_font)
    content = bytes(data.get_data()[:data.Misc_VirtualSize])
    font, separator, license_text = (content[:font_size], content[font_size:font_size + 1], content[font_size + 1:])
    assert font == expected_font and separator == b'\x00' and (sha(license_text) == LICENSE_HASH)
    return (source, candidate, data.VirtualAddress, font)

def verify_handoff(source, candidate, font_rva, font, accepted):
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    base = candidate.OPTIONAL_HEADER.ImageBase
    image = candidate.get_memory_mapped_image()
    cpu.mem_map(base, len(image) + 4095 & ~4095)
    cpu.mem_write(base, image)
    shim, stack = (805306368, 1073741824)
    cpu.mem_map(shim, 4096)
    cpu.mem_map(stack, 16384)
    initial_sp = stack + 12288
    iat = candidate.DIRECTORY_ENTRY_IMPORT[-1].imports[0].address
    cpu.mem_write(iat, struct.pack('<I', shim))
    cpu.mem_write(shim, b'\x8bD$\x10\xc7\x00' + struct.pack('<I', int(accepted)) + b'\xb8' + struct.pack('<I', 4660 if accepted else 0) + b'\xb9#\x01\x00\x00\xbaV\x04\x00\x00\xf8\xc2\x10\x00')
    registers = {UC_X86_REG_EAX: 270544960, UC_X86_REG_ECX: 540033104, UC_X86_REG_EDX: 809521248, UC_X86_REG_EBX: 1079009392, UC_X86_REG_ESP: initial_sp, UC_X86_REG_EBP: 1348497536, UC_X86_REG_ESI: 1617985680, UC_X86_REG_EDI: 1887473824, UC_X86_REG_EFLAGS: 2775}
    for reg, value in registers.items():
        cpu.reg_write(reg, value)
    calls = []

    def check_args(machine, address, size, unused):
        del address, size, unused
        sp = machine.reg_read(UC_X86_REG_ESP)
        _, pointer, length, reserved, count = struct.unpack('<IIIII', machine.mem_read(sp, 20))
        assert (pointer, length, reserved) == (base + font_rva, len(font), 0)
        assert count == initial_sp - 40 and machine.mem_read(count, 4) == bytes(4)
        assert machine.mem_read(pointer, length) == font
        calls.append(pointer)
    old_entry = base + source.OPTIONAL_HEADER.AddressOfEntryPoint
    cpu.hook_add(UC_HOOK_CODE, check_args, begin=shim, end=shim)
    cpu.emu_start(base + candidate.OPTIONAL_HEADER.AddressOfEntryPoint, old_entry, count=64)
    assert cpu.reg_read(UC_X86_REG_EIP) == old_entry and calls == [base + font_rva]
    assert all((cpu.reg_read(reg) == value for reg, value in registers.items()))

def required_characters():
    sys.path.insert(0, str(Path.home() / _ptp_config.value('input_c0e675e513')))
    import mysteria_pc_text as malie
    script = (BASE_PAYLOAD / 'system' / 'exec.dat').read_bytes()
    assert sha(script) == EXEC_HASH
    parsed = malie.parse_exec(script)
    characters = set((REPORT / 'original-visible-body-characters.txt').read_text(encoding='utf-8'))
    assert len(parsed['indices']) == 26086
    for offset, size in parsed['indices']:
        raw = parsed['strings'][offset:offset + size].decode('utf-16-le')
        body, _ = malie.decode(raw, '亨利艾塔')
        characters.update(body)
    updates = json.loads((REPORT / 'translated-full-exec-build.json').read_text(encoding='utf-8'))
    assert updates['output_sha256'] == EXEC_HASH and len(updates['vm_string_updates']) == 338
    for entry in updates['vm_string_updates']:
        text = malie.vm_string(parsed, entry['new_offset'])
        assert text == entry['translation']
        characters.update(text)
    with (WORK / 'auxiliary-frozen-translations.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            characters.update(row['source'])
            characters.update(row['frozen_translation'])
    characters.update((chr(value) for value in (*range(32, 127), *range(160, 256))))
    return ''.join(sorted((char for char in characters if unicodedata.category(char) not in ('Cc', 'Cf'))))

def verify_gdi(font, characters):
    gdi = C.WinDLL('gdi32')
    void = C.c_void_p

    def api(name, result, *args):
        function = getattr(gdi, name)
        function.restype, function.argtypes = (result, args)
        return function
    add = api('AddFontMemResourceEx', void, void, C.c_ulong, void, C.POINTER(C.c_ulong))
    remove = api('RemoveFontMemResourceEx', C.c_int, void)
    create_dc = api('CreateCompatibleDC', void, void)
    create_font = api('CreateFontIndirectW', void, void)
    select = api('SelectObject', void, void, void)
    face = api('GetTextFaceW', C.c_int, void, C.c_int, C.c_wchar_p)
    indices = api('GetGlyphIndicesW', C.c_ulong, void, C.c_wchar_p, C.c_int, C.POINTER(C.c_ushort), C.c_ulong)
    delete_dc = api('DeleteDC', C.c_int, void)
    delete_font = api('DeleteObject', C.c_int, void)
    count = C.c_ulong()
    buffer = C.create_string_buffer(font)
    resource = add(buffer, len(font), None, C.byref(count))
    assert resource and count.value > 0
    dc = create_dc(None)
    assert dc
    try:
        for size in (16, 20, 24, 29):
            request = struct.pack('<5i8B', -size, 0, 0, 0, 400, 0, 0, 0, 128, 0, 0, 3, 0)
            request += FAMILY.encode('utf-16-le').ljust(64, b'\x00')
            handle = create_font(C.create_string_buffer(request))
            assert handle
            original = select(dc, handle)
            try:
                actual = C.create_unicode_buffer(128)
                assert face(dc, len(actual), actual) and actual.value == FAMILY, actual.value
                glyphs = (C.c_ushort * len(characters))()
                assert indices(dc, characters, len(characters), glyphs, 1) != 4294967295
                missing = [char for char, glyph in zip(characters, glyphs) if glyph in (0, 65535)]
                assert not missing, (size, missing)
            finally:
                select(dc, original)
                assert delete_font(handle)
    finally:
        assert delete_dc(dc)
        assert remove(resource)
if __name__ == '__main__':
    raw = (STAGE / 'grimmDC.exe').read_bytes()
    source, candidate, font_rva, font = verify_pe(raw)
    for accepted in (True, False):
        verify_handoff(source, candidate, font_rva, font, accepted)
    characters = required_characters()
    with TTFont(BytesIO(font)) as parsed:
        missing = [char for char in characters if ord(char) not in parsed.getBestCmap()]
        assert not missing, missing
    verify_gdi(font, characters)
    print(json.dumps({'exe_sha256': sha(raw), 'embedded_font_sha256': sha(font), 'license_sha256': LICENSE_HASH, 'font_family_selected': FAMILY, 'font_sizes_px': [16, 20, 24, 29], 'required_characters': len(characters), 'missing_characters': [], 'font_api_succeeded_in_isolated_test': True, 'x86_handoff_both_api_results_passed': True, 'runtime_tested': False, 'game_launched': False}, indent=2))
