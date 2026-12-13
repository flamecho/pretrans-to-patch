"""Exercise the exact title's CPU UF loader, UTF-8 decoder and glyph-size reader."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import struct
import zipfile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3
from repair_beasts_display import ARCHIVE, CONTROLS, FONT_NAMES, FULL, NICK, OUT, PREFIX, WORK, save
from bws_ffu_font import read_uf, utf8key
from build_bws_patch import CPK
from cpk_stream_repack import file_sha

def main():
    proof = json.loads((OUT / 'independent_verification.json').read_text('utf-8'))
    assert file_sha(ARCHIVE) == proof['archive_sha256']
    with zipfile.ZipFile(ARCHIVE) as package:
        supplements = json.loads(package.read('补译记录.json'))
    supplemental = set(''.join((CONTROLS.sub('', row['target']) for row in supplements)))
    story_chars = set(json.loads((WORK / 'targets/proof.json').read_text('utf-8'))['required_characters']) | supplemental
    system_chars = supplemental | set(FULL + NICK + 'ＡＢＣＤＥＦＧＨＩＪ0123456789')
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    code = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    assert nso[64:96].hex() == '83a298c6e57520bbb7347cf7bcfb449ddbf3a4e5000000000000000000000000'
    cpu.mem_map(0, len(code) + 65535 & ~65535)
    cpu.mem_write(0, code)
    arena = 1073741824
    cpu.mem_map(arena, 33554432)
    sample, raw, end = (arena + 1048576, arena + 2097152, arena + 589824)

    def invoke(address, *args):
        for register, value in zip((UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3), args):
            cpu.reg_write(register, value)
        cpu.reg_write(UC_ARM64_REG_SP, arena + 524288)
        cpu.reg_write(UC_ARM64_REG_LR, end)
        cpu.emu_start(address, end, count=300000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == end
        return cpu.reg_read(UC_ARM64_REG_X0)
    path = OUT / 'readback/SYSTEM.CPK'
    assert file_sha(path) == proof['payloads'][PREFIX + 'SYSTEM.CPK']
    archive = CPK(str(path))
    result = {}
    try:
        for name in FONT_NAMES:
            entry = next((row for row in archive.entries if row['name'] == 'WINDOW/FONT/' + name))
            blob = archive.raw(entry)
            font = read_uf(blob)
            cpu.mem_write(arena, bytes(147456))
            cpu.mem_write(raw, blob)
            assert invoke(1331536, arena, raw) == 0
            required = system_chars if name == 'sysfont.ffu' else story_chars
            for char in sorted(required):
                encoded = char.encode()
                assert len(encoded) <= 4
                cpu.mem_write(sample, encoded.ljust(16, b'\x00') + bytes(16))
                assert invoke(1334428, arena, sample, sample + 16) == 0
                key, length = struct.unpack('<II', cpu.mem_read(sample + 16, 8))
                assert key == utf8key(char) and length == len(encoded)
                assert invoke(1337440, arena, key, sample + 24, sample + 28) == 1, (name, char)
                assert struct.unpack('<II', cpu.mem_read(sample + 24, 8)) == font.glyphs[font.mapping[key]][:2]
            result[name] = {'checked_characters': len(required), 'glyphs': len(font.glyphs), 'transparent_index': font.prefix[3]}
    finally:
        archive.f.close()
    report = dict(status='native_font_lookup_pass', archive_sha256=proof['archive_sha256'], version=proof['version'], loader='0x145150', utf8='0x145C9C', glyph_size='0x146860', fonts=result, runtime_tested=False)
    save(OUT / 'native_font_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
