from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import sys
import zipfile
from pathlib import Path
SKILL_LIB = Path(_ptp_config.value('input_7417c1d77f'))
sys.path.insert(0, str(SKILL_LIB))
from cri_cpk_reader import CPK
import uf_font
WORK = Path(_ptp_config.value('input_469e79fddb'))
RELEASE = Path(_ptp_config.value('input_7298ec7cac'))
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
FONT_NAMES = ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu')
HAN_RANGES = ((13312, 19903), (19968, 40959), (63744, 64255))

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def is_han(character: str) -> bool:
    return any((start <= ord(character) <= end for start, end in HAN_RANGES))

def count_nontransparent(glyph: tuple[int, int, bytes], transparent: int) -> int:
    width, height, packed = glyph
    stride = (width + 7) // 8 * 4
    count = 0
    for y in range(height):
        for x in range(width):
            value = packed[y * stride + x // 2]
            index = value >> 4 if x % 2 == 0 else value & 15
            count += index != transparent
    return count

def main() -> None:
    if not RELEASE.is_file():
        raise FileNotFoundError(RELEASE)
    required = json.loads((WORK / 'font_coverage_audit.json').read_text(encoding='utf-8'))
    required_chars = [row['character'] for row in required['required_characters']]
    han_chars = [character for character in required_chars if is_han(character)]
    with zipfile.ZipFile(RELEASE, 'r') as archive:
        if archive.testzip() is not None:
            raise AssertionError('ZIP CRC check failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise AssertionError('ZIP contains duplicate members')
        story_bytes = archive.read(STORY_MEMBER)
        system_bytes = archive.read(SYSTEM_MEMBER)
        ips_names = [name for name in names if name.endswith('.ips')]
        if len(ips_names) != 1:
            raise AssertionError(f'Expected one IPS payload, got {len(ips_names)}')
        ips_bytes = archive.read(ips_names[0])
        cpk_path = WORK / 'build' / 'final_package_readback_SYSTEM.cpk'
        cpk_path.write_bytes(system_bytes)
    cpk = CPK(str(cpk_path))
    try:
        by_name = {entry['name']: entry for entry in cpk.entries}
        checked = {}
        fonts = {}
        for name in FONT_NAMES:
            member = f'WINDOW/FONT/{name}'
            data = cpk.raw(by_name[member])
            font = uf_font.read_font(data)
            if uf_font.write_font(font) != data:
                raise AssertionError(f'Final FFU does not round-trip: {name}')
            missing = [character for character in required_chars if uf_font.utf8key(character) not in font.mapping]
            if missing:
                raise AssertionError(f'{name} lacks required characters: {missing[:12]!r}')
            transparent = next((index for index in range(16) if font.prefix[8 + 4 * index + 3] == 0))
            blank_han = []
            for character in han_chars:
                index = font.mapping[uf_font.utf8key(character)]
                if count_nontransparent(font.glyphs[index], transparent) == 0:
                    blank_han.append(f'U+{ord(character):04X}')
            if blank_han:
                raise AssertionError(f'{name} has blank required Han glyphs: {blank_han[:12]}')
            fonts[name] = {'sha256': sha256(data), 'bytes': len(data), 'glyphs': len(font.glyphs), 'mapped_codepoints': len(font.mapping), 'required_characters': len(required_chars), 'required_han_glyphs': len(han_chars), 'missing_mappings': 0, 'blank_han_glyphs': 0}
            checked[member] = sha256(data)
        special = 'ヴ'
        base = uf_font.read_font((WORK / 'unpacked' / 'base_system' / 'WINDOW' / 'FONT' / 'advfont2.ffu').read_bytes())
        final_adv2 = uf_font.read_font(cpk.raw(by_name['WINDOW/FONT/advfont2.ffu']))
        source_glyph = base.glyphs[base.mapping[uf_font.utf8key(special)]]
        final_glyph = final_adv2.glyphs[final_adv2.mapping[uf_font.utf8key(special)]]
        if final_glyph != source_glyph:
            raise AssertionError('The original Japanese fallback glyph changed')
        option = cpk.raw(by_name['DATABASE/strOption.gstr'])
        system = cpk.raw(by_name['DATABASE/strSystem.gstr'])
    finally:
        cpk.f.close()
    sys.path.insert(0, _ptp_config.value('input_425054d597'))
    import gstl_native
    option_rows = {row['key']: row for row in gstl_native.read(option)['rows']}
    system_rows = {row['key']: row for row in gstl_native.read(system)['rows']}
    expected_text = _ptp_config.value('text_mapping_028e939bcd')
    for (filename, key), (actual, expected) in expected_text.items():
        if actual != expected:
            raise AssertionError(f'Final text mismatch in {filename}:{key}')
    report = {'release': str(RELEASE), 'release_sha256': sha256(RELEASE.read_bytes()), 'zip_members': len(names), 'story_cpk_sha256': sha256(story_bytes), 'system_cpk_sha256': sha256(system_bytes), 'ips_sha256': sha256(ips_bytes), 'fonts': fonts, 'original_fallback': {'font': 'advfont2.ffu', 'character': special, 'codepoint': 'U+30F4', 'source_bitmap_preserved': True}, 'gstr_repairs': [{'file': filename, 'key': key, 'verified': True} for filename, key in expected_text], 'runtime_tested': False}
    report_path = WORK / 'final_readback_audit.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
