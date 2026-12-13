"""Injective native CP932 aliases; preserve all defined original conversions."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import struct
from hyakki_intake import REPORT, WORK, save_json, sha256
from hyakki_native_analysis import ELF, CODE
TABLE = 1235762
REVERSE_PAGES = 1376840
MAP_PATH = REPORT / 'native_character_encoding_map.json'

def table_offset(code: int) -> int:
    lead, trail = (code >> 8, code & 255)
    assert 129 <= lead <= 159 or 224 <= lead <= 252
    assert 64 <= trail <= 126 or 128 <= trail <= 252
    return TABLE + 2 * (188 * (lead - (129 if lead < 160 else 193)) + trail - (64 if trail < 127 else 65))

def forward(code: int, image: bytes=CODE) -> int:
    if code < 128:
        return code
    if 161 <= code < 224:
        return code + 65216
    value = struct.unpack_from('<H', image, table_offset(code))[0]
    return value if value else 12307

def reverse(cp: int, image: bytes=CODE) -> int:
    page = struct.unpack_from('<I', image, REVERSE_PAGES + 4 * (cp >> 8))[0]
    return struct.unpack_from('<H', image, page + 2 * (cp & 255))[0] if page else 0

def load_map() -> dict[int, int]:
    return {int(row['codepoint'], 16): int(row['encoded'], 16) for row in json.loads(MAP_PATH.read_text(encoding='utf-8'))['characters']}

def encode(text: str, mapping=None) -> bytes:
    mapping = load_map() if mapping is None else mapping
    result = bytearray()
    for c in text:
        if ord(c) < 128:
            assert c != '\x00'
            result.append(ord(c))
        else:
            value = mapping[ord(c)]
            result.extend(value.to_bytes(1 if value < 256 else 2, 'big'))
    return bytes(result)

def decode(data: bytes, image: bytes) -> str:
    out = []
    index = 0
    while index < len(data):
        value = data[index]
        index += 1
        if 129 <= value <= 159 or 224 <= value <= 252:
            assert index < len(data)
            value = value << 8 | data[index]
            index += 1
        out.append(chr(forward(value, image)))
    return ''.join(out)

def main():
    import hyakki_font_preview as codec
    required = {ord(c) for c in (REPORT / 'final_required_characters.txt').read_text(encoding='utf-8')}
    required.update((32, 12288))
    original_font_points = set(codec.read_fnt(codec.native_font_path('font14a.fnt').read_bytes())['glyphs'])
    original_display_points = set(original_font_points)
    inventory = [json.loads(line) for line in (REPORT / 'script_events.jsonl').read_text(encoding='utf-8').splitlines()]
    for row in inventory:
        original_display_points.update((ord(c) for c in row.get('raw_text', '')))
        original_display_points.update((ord(c) for value in row.get('attrs', {}).values() for c in value))
    native_strings = json.loads((REPORT / 'native_string_candidates.json').read_text(encoding='utf-8'))
    for row in native_strings:
        if 1277904 <= row['address'] <= 1302784:
            original_display_points.update((ord(c) for c in row['text']))
    source_codes = {}
    undefined = []
    for lead in list(range(129, 160)) + list(range(224, 253)):
        for trail in list(range(64, 127)) + list(range(128, 253)):
            code = lead << 8 | trail
            cp = struct.unpack_from('<H', CODE, table_offset(code))[0]
            if cp:
                source_codes.setdefault(cp, []).append(code)
            else:
                undefined.append(code)
    for code in list(range(1, 128)) + list(range(161, 224)):
        source_codes.setdefault(forward(code), []).append(code)
    chosen = {}
    needs_alias = []
    for cp in sorted(required):
        old = reverse(cp)
        if 65377 <= cp <= 65439:
            double_codes = [code for code in source_codes.get(cp, []) if code > 255]
            if double_codes:
                chosen[cp] = double_codes[0]
            else:
                needs_alias.append(cp)
        elif old and forward(old) == cp:
            chosen[cp] = old
        elif cp in source_codes:
            chosen[cp] = source_codes[cp][0]
        else:
            needs_alias.append(cp)
    unused = [code for cp, codes in source_codes.items() if cp not in original_display_points | required for code in codes if code > 255]
    unused.sort(key=lambda code: (0 if code >= 61504 else 1, code))
    alias_slots = undefined + unused
    assert len(needs_alias) <= len(alias_slots), (len(needs_alias), len(alias_slots))
    edited = bytearray(CODE)
    changes = []
    for cp, code in zip(needs_alias, alias_slots):
        offset = table_offset(code)
        old_cp = struct.unpack_from('<H', CODE, offset)[0]
        assert old_cp == 0 or old_cp not in original_display_points | required
        struct.pack_into('<H', edited, offset, cp)
        chosen[cp] = code
        changes.append({'virtual_address': offset, 'file_offset': offset + 192, 'before': old_cp.to_bytes(2, 'little').hex(), 'after': cp.to_bytes(2, 'little').hex(), 'kind': 'forward', 'codepoint': f'{cp:04X}', 'encoded': f'{code:04X}', 'original_codepoint': f'{old_cp:04X}', 'original_font_or_input_or_display_uses_slot': False})
    for cp, code in sorted(chosen.items()):
        if cp < 128:
            continue
        page = struct.unpack_from('<I', CODE, REVERSE_PAGES + 4 * (cp >> 8))[0]
        assert page, (hex(cp), 'No native reverse page; do not append without relocation proof')
        offset = page + 2 * (cp & 255)
        old = struct.unpack_from('<H', CODE, offset)[0]
        if old == code:
            continue
        assert old == 0 or forward(old) != cp or (65377 <= cp <= 65439 and old < 256), (hex(cp), 'would replace a valid original reverse mapping')
        struct.pack_into('<H', edited, offset, code)
        changes.append({'virtual_address': offset, 'file_offset': offset + 192, 'before': old.to_bytes(2, 'little').hex(), 'after': code.to_bytes(2, 'little').hex(), 'kind': 'reverse', 'codepoint': f'{cp:04X}', 'encoded': f'{code:04X}'})
    assert len(set(chosen.values())) == len(chosen)
    image = bytes(edited)
    for cp, code in chosen.items():
        assert forward(code, image) == cp, (hex(cp), hex(code))
        if cp >= 128:
            assert reverse(cp, image) == code
        assert decode(encode(chr(cp), chosen), image) == chr(cp)
    original_nonzero = 0
    for cp, codes in source_codes.items():
        if cp not in original_display_points:
            continue
        for code in codes:
            assert forward(code, image) == cp, ('original mapping displaced', hex(code), hex(cp))
            original_nonzero += 1
    target = WORK / 'build' / 'encoding_stage.elf'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(ELF[:192] + image)
    result = {'characters': [{'character': chr(cp), 'codepoint': f'{cp:04X}', 'encoded': f'{code:02X}' if code < 256 else f'{code:04X}', 'new_alias': cp in needs_alias} for cp, code in sorted(chosen.items())], 'changes': changes, 'native_forward_va': '0x12A58', 'native_reverse_va': '0x12B78', 'native_forward_table_va': hex(TABLE), 'aliases': len(needs_alias), 'undefined_original_slots': len(undefined), 'defined_original_codes_preserved': original_nonzero, 'original_font_codepoints_preserved': len(original_font_points), 'protected_original_display_and_input_codepoints': len(original_display_points), 'additional_unused_original_glyph_slots': len(unused), 'source_elf_sha256': sha256(ELF), 'target_encoding_elf_sha256': sha256(target.read_bytes()), 'runtime_tested': False}
    save_json(MAP_PATH, result)
    print(json.dumps({k: v for k, v in result.items() if k not in ('characters', 'changes')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
