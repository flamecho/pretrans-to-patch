"""Static native-reader evidence for ULJM06184; never executes the game."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
import re
import struct
import sys
from pathlib import Path
from hyakki_intake import REPORT, WORK, save_json
sys.path.insert(0, str(WORK / 'python_deps'))
import capstone
ELF = (WORK / 'game_code' / 'SYSDIR_EBOOT.BIN.dec').read_bytes()
CODE = ELF[192:]
DIS = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)

def cstring(address: int, limit: int=2048) -> str:
    if not 0 <= address < len(CODE):
        return ''
    end = CODE.find(b'\x00', address, address + limit)
    if end == -1:
        return ''
    try:
        return CODE[address:end].decode('cp932')
    except UnicodeError:
        return ''

def instructions(start=0, end=1359872):
    for address in range(start, min(end, len(CODE)), 4):
        rows = list(DIS.disasm(CODE[address:address + 4], address, count=1))
        if rows:
            yield rows[0]

def disassemble(start: int, length: int):
    for ins in instructions(start, start + length):
        print(f'{ins.address:08x}: {ins.mnemonic:10} {ins.op_str}')

def address_references() -> list[dict]:
    """Conservative straight-line address leads; not a reachability proof."""
    values = {}
    rows = []
    for ins in instructions():
        op = ins.mnemonic
        args = ins.op_str.replace('$', '').split(', ')
        if op == 'lui':
            values[args[0]] = int(args[1], 0) << 16
        elif op in ('addiu', 'ori') and args[1] in values:
            base = values[args[1]]
            imm = int(args[2], 0)
            value = (base + imm if op == 'addiu' else base | imm) & 4294967295
            values[args[0]] = value
            if 1245184 <= value < len(CODE):
                rows.append({'address': ins.address, 'value': value, 'instruction': op + ' ' + ins.op_str, 'text': cstring(value)[:300]})
        elif op == 'move':
            if args[1] in values:
                values[args[0]] = values[args[1]]
            else:
                values.pop(args[0], None)
        elif op in ('lw', 'lbu', 'lb', 'lh', 'lhu', 'addu', 'subu', 'sll', 'srl', 'sra', 'mflo', 'mfc1'):
            values.pop(args[0], None)
        elif op in ('jr', 'j'):
            values.clear()
        elif op in ('jal', 'jalr'):
            for register in ('v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9'):
                values.pop(register, None)
    return rows

def scan_strings() -> list[dict]:
    rows = []
    for match in re.finditer(b'[^\\x00]+', CODE[1245184:1359872]):
        address = 1245184 + match.start()
        raw = match.group()
        if len(raw) < 2 or len(raw) > 4000:
            continue
        try:
            text = raw.decode('cp932')
        except UnicodeError:
            continue
        if any(('\u3040' <= c <= '鿿' for c in text)) and all((c >= ' ' or c in '\r\n\t' for c in text)):
            rows.append({'address': address, 'file_offset': address + 192, 'bytes': len(raw), 'text': text})
    return rows

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['dis', 'table', 'scan', 'refs'])
    parser.add_argument('start', nargs='?', default='0x150d00')
    parser.add_argument('length', nargs='?', default='0x200')
    args = parser.parse_args()
    start, length = (int(args.start, 0), int(args.length, 0))
    if args.mode == 'dis':
        disassemble(start, length)
    elif args.mode == 'table':
        for address in range(start, start + length, 4):
            value = struct.unpack_from('<I', CODE, address)[0]
            print(f'{address:08x}: {value:08x} {cstring(value)[:100]!r}')
    elif args.mode == 'scan':
        rows = scan_strings()
        save_json(REPORT / 'native_string_candidates.json', rows)
        for row in rows:
            print(f"{row['address']:08x} {row['text']!r}")
    else:
        rows = address_references()
        save_json(REPORT / 'native_address_reference_leads.json', rows)
        for row in rows:
            if start <= row['value'] < start + length:
                print(f"{row['address']:08x}: {row['instruction']} -> {row['value']:08x} {row['text']!r}")
if __name__ == '__main__':
    main()
