"""Minimal script parser helpers for the PSV VANDEAD CARNIVAL builder."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import re
import struct
TEXT, WAIT, SPEAK, SELECT, CLEAR = (1210, 1211, 1212, 1433, 1448)
PUNCT_MAP = str.maketrans({'ゝ': '!!', 'ゞ': '!?'})
NAME = {'#Name[1]': '小森', '#Name[2]': 'ユイ'}
CONTROL = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')

def fix_punct(text):
    return None if text is None else text.translate(PUNCT_MAP)

def instrs(data):
    start = data.find(b'CODE_START_')
    if start < 0:
        return []
    offset = start + 12
    instructions = []
    while offset + 16 <= len(data):
        _instruction, opcode, parameter_count, length = struct.unpack_from('<4I', data, offset)
        if length < 16 or length % 4 or offset + length > len(data) or (parameter_count > 256):
            break
        if offset + 16 + 12 * parameter_count > offset + length:
            break
        instructions.append((offset, opcode, parameter_count, length))
        offset += length
    return instructions

def params(data, offset, parameter_count):
    return [struct.unpack_from('<I', data, offset + 16 + 12 * index)[0] for index in range(parameter_count)]

def rec(data, pointer):
    if not 16 <= pointer <= len(data) - 16:
        return None
    _first, word_count, kind, length = struct.unpack_from('<4I', data, pointer)
    if word_count != length // 4 or kind != 1 or length <= 0 or (pointer + 16 + length > len(data)):
        return None
    try:
        return fix_punct(data[pointer + 16:pointer + 16 + length].split(b'\x00', 1)[0].decode('cp932'))
    except UnicodeDecodeError:
        return None

def clean(text):
    for token, value in NAME.items():
        text = text.replace(token, value)
    return CONTROL.sub('', text)

def scene_key(path):
    basename = os.path.basename(path)
    match = re.match('^(\\d+)', basename)
    return (int(match.group(1)) if match else 9999, basename.casefold())
