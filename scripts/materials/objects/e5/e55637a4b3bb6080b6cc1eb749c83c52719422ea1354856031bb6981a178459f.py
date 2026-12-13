"""Center system popups on their own box without moving controls or other text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import re
import struct
from a64_refs import refs
from build_ghp_native_wrap import branch, compile_scattered
from repair_mouju_display import NATIVE_UI, SYSTEM_TOKENS
MARKER = '#Align[2]'
SITE = 1010572
STARTUP = (2517368, 2517434, 2517497, 2517788, 2531318)
POPUPS = (2521107, 2521181, 2521557, 2521659, 2521699, 2521765, 2521811, 2521888, 2521998, 2522044, 2522545, 2522591, 2523584, 2523634, 2524245, 2524719, 2524864, 2525691, 2526102, 2526428, 2526496, 2526587, 2529971, 2530217, 2530352, 2530837)
DIARY_TITLE, DIARY_END = (2526290, 2526314)

def ips_records(blob):
    assert blob.startswith(b'PATCH') and blob.endswith(b'EOF')
    cursor, records = (5, {})
    while cursor < len(blob) - 3:
        start = int.from_bytes(blob[cursor:cursor + 3], 'big') - 256
        size = int.from_bytes(blob[cursor + 3:cursor + 5], 'big')
        cursor += 5
        assert size and start not in records
        records[start] = blob[cursor:cursor + size]
        cursor += size
    assert cursor == len(blob) - 3
    return records

def build_ips(image, nso, previous, work):
    text_size, ro_start, ro_size = struct.unpack_from('<I8xII', nso, 24)
    targets = refs(image, text_size)
    old = ips_records(previous)
    records = dict(old)
    strings = {}
    for address in (*STARTUP, *POPUPS, DIARY_TITLE, DIARY_END):
        base = old[address].rstrip(b'\x00').decode('utf-8')
        assert base == NATIVE_UI[address]
        target = re.sub('[ \u3000]+', '', base)
        if address == 2522591:
            target = '#Scale[0.9]选择这段故事吗？'
        assert SYSTEM_TOKENS.findall(target) == SYSTEM_TOKENS.findall(base)
        strings[address] = target if address == DIARY_END else MARKER + target
    for address in (*STARTUP, *POPUPS):
        end = image.index(0, address) + 1
        payload = strings[address].encode('utf-8') + b'\x00'
        assert ro_start <= address < end <= ro_start + ro_size and len(payload) <= end - address, hex(address)
        assert address in targets.values() and (not any((address < target < end for target in targets.values())))
        records[address] = payload
    label = strings[DIARY_TITLE].encode('utf-8') + b'\x00'
    suffix = strings[DIARY_END].encode('utf-8') + b'\x00'
    relocated = DIARY_TITLE + len(label)
    assert image.index(0, DIARY_TITLE) + 1 == DIARY_END
    assert relocated + len(suffix) <= image.index(0, DIARY_END) + 1
    assert {target for target in targets.values() if DIARY_TITLE <= target < relocated + len(suffix)} == {DIARY_TITLE, DIARY_END}
    caller, = (site for site, address in targets.items() if address == DIARY_END)
    add, = struct.unpack_from('<I', image, caller)
    assert add & 4290772992 == 2432696320 and DIARY_END >> 12 == relocated >> 12
    records[caller] = struct.pack('<I', add & ~(4095 << 10) | (relocated & 4095) << 10)
    records[DIARY_TITLE] = label + suffix
    del records[DIARY_END]
    assert image[SITE:SITE + 4] == bytes.fromhex('0028221e')
    compiled, symbols, units = compile_scattered(image, text_size, assembly=Path(__file__).with_suffix('.S'), output=work, native_symbols={'center_marker': POPUPS[0], 'native_prompt_resume': SITE + 4}, globals_=('mouju_prompt_anchor',))
    records[SITE] = branch(SITE, symbols['mouju_prompt_anchor'])
    records.update(((address, payload) for address, payload in compiled if address < text_size))
    patched = bytearray(image)
    result = bytearray(b'PATCH')
    upper = 0
    for address, payload in sorted(records.items()):
        assert upper <= address and address + len(payload) <= len(image)
        upper = address + len(payload)
        result.extend((address + 256).to_bytes(3, 'big') + len(payload).to_bytes(2, 'big') + payload)
        patched[address:upper] = payload
    result.extend(b'EOF')
    assert ips_records(result) == records
    assert all((records[address] == value for address, value in old.items() if address not in strings))
    assert refs(patched, text_size)[caller] == relocated
    return (bytes(result), bytes(patched), strings, {'native_hook': hex(SITE), 'native_code_units': len(units), 'relocated_diary_suffix': hex(relocated), 'strings': {hex(address): text for address, text in strings.items()}})
