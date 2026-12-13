raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import glob
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from digit_scd import parse_container
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCD_DIR = os.path.join(ROOT, _ptp_config.value('input_87970941ad'), 'scd')
OUT = os.path.join(ROOT, '提取结果', '[NS-JP]数乱digit For Nintendo Switch.txt')
HEROINE_GIVEN = '紘可'

def walk(bytecode):
    offset = 0
    while offset + 4 <= len(bytecode):
        opcode, length = struct.unpack_from('<HH', bytecode, offset)
        if length < 4 or offset + length > len(bytecode):
            raise ValueError(f'invalid opcode length at {offset:#x}')
        yield (opcode, bytecode[offset + 4:offset + length])
        offset += length

def parse_message(payload):
    if len(payload) < 12:
        return None
    speaker = struct.unpack_from('<H', payload, 6)[0]
    label_length = struct.unpack_from('<H', payload, 10)[0]
    position = 12 + label_length
    if position + 2 > len(payload):
        return None
    name_length = struct.unpack_from('<H', payload, position)[0]
    position += 2
    if position + name_length + 2 > len(payload):
        return None
    name = payload[position:position + name_length]
    position += name_length
    text_length = struct.unpack_from('<H', payload, position)[0]
    position += 2
    if position + text_length > len(payload):
        return None
    return (speaker, name, payload[position:position + text_length])

def clean(text):
    value = text.decode('utf-8').rstrip('\x00')
    value = value.replace('#', '')
    value = value.replace('&', HEROINE_GIVEN)
    value = value.replace('\\\u3000', '')
    value = value.replace('\\', '')
    return value.strip()

def extract():
    paths = sorted(glob.glob(os.path.join(SCD_DIR, '*')))
    paths = [path for path in paths if os.path.isfile(path) and (not os.path.basename(path).startswith('EV8'))]
    lines = []
    file_count = 0
    message_count = 0
    for path in paths:
        data = open(path, 'rb').read()
        _, bytecode_offset, bytecode_size = parse_container(data)
        bytecode = data[bytecode_offset:bytecode_offset + bytecode_size]
        file_count += 1
        for opcode, payload in walk(bytecode):
            if opcode != 16:
                continue
            message = parse_message(payload)
            if message is None:
                raise ValueError(f'invalid message in {os.path.basename(path)}')
            text = clean(message[2])
            if not text:
                continue
            message_count += 1
            lines.append(text)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(lines))
        output.write('\n')
    print(f'files={file_count} messages={message_count} lines={len(lines)}')
    print(f'bytes={os.path.getsize(OUT)}')
if __name__ == '__main__':
    extract()
