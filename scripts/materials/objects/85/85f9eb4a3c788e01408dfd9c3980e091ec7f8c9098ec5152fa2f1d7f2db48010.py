# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Japanese dialogue and choices from the verified PCSG00787 SCD records."""
from collections import Counter
from pathlib import Path
import argparse
import re
import struct
from gakuenk_extract import game_files

def parse_choices(data):
    count, = struct.unpack_from('<I', data)
    pos = 4
    result = {}
    for _ in range(count):
        size, scene_id, index, nopt, _flag = struct.unpack_from('<IIIIi', data, pos)
        end = pos + size
        cursor = pos + 68
        assert cursor <= end <= len(data) and nopt > 0, pos
        key = (scene_id, index)
        assert key not in result, key
        rows = []
        for _ in range(nopt):
            assert cursor + 4 <= end, key
            length, = struct.unpack_from('<I', data, cursor)
            cursor += 4
            assert length > 0 and length % 4 == 0 and (cursor + length <= end), key
            field = data[cursor:cursor + length]
            text, _, padding = field.partition(b'\x00')
            assert text and (not any(padding)), key
            rows.append(text.decode('utf-8'))
            cursor += length
        assert not any(data[cursor:end]), key
        result[key] = rows
        pos = end
    assert pos == len(data), pos
    return result

def read_string(data, pos, end):
    if pos + 2 > end:
        raise ValueError('String length outside record')
    size, = struct.unpack_from('<H', data, pos)
    stop = pos + 2 + size
    if stop > end:
        raise ValueError('String outside record')
    return (data[pos + 2:stop].rstrip(b'\x00').decode('utf-8'), stop)

def extract(scd, choice_data, *, staged=False):
    scenes = {}
    for name, data in scd:
        if scenes.setdefault(name, data) != data:
            raise ValueError(f'Distinct copies of {name}')
    choices = parse_choices(choice_data)
    assert len(scenes) == 433 and len(scd) == (433 if staged else 866)
    assert len(choices) == struct.unpack_from('<I', choice_data)[0] == 142
    rows = []
    seen = Counter()
    counts = Counter()

    def clean(s):
        return s.replace('\\', '').replace('&', '未白')
    for name, data in sorted(scenes.items()):
        pos = 0
        while pos < len(data):
            op, length = struct.unpack_from('<HH', data, pos)
            end = pos + length
            assert 4 <= length and end <= len(data), (name, pos, length)
            if op in (16, 17):
                voice, slot = read_string(data, pos + 14, end)
                speaker, slot = read_string(data, slot, end)
                text, slot = read_string(data, slot, end)
                assert not any(data[slot:end]), (name, pos, slot)
                assert voice == '-1' or re.fullmatch('[0-9_]+', voice), voice
                assert text and speaker not in {'-1', '-'}, (name, pos, text, speaker)
                counts[f'op{op:02x}'] += 1
                speaker = clean(speaker)
                text = clean(text)
                rows.append(f'{speaker}「{text}」' if speaker else text)
            elif op == 97:
                assert length == 20, (name, pos, length)
                key = struct.unpack_from('<II', data, pos + 4)
                rows.extend(map(clean, choices[key]))
                seen[key] += 1
            pos = end
            counts['commands'] += 1
    assert seen == dict.fromkeys(choices, 1)
    assert len(rows) == counts['op10'] + counts['op11'] + 423
    assert all((row and row.strip() and (not any((ord(c) < 32 or c == '�' for c in row))) for row in rows))
    return (rows, counts)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('data', 'output'):
        p.add_argument(n, type=Path)
    p.add_argument('--staged', action='store_true', help='Read decrypted SCD files and CHOICE.BIN directly')
    a = p.parse_args()
    if a.staged:
        scd = [(f.name, f.read_bytes()) for f in a.data.glob('*.SCD')]
        choice = (a.data / 'CHOICE.BIN').read_bytes()
    else:
        scd, core = game_files(a.data / 'DATA.PAK', a.data / 'CORE.DAT')
        choice = core['CHOICE.BIN']
    rows, counts = extract(scd, choice, staged=a.staged)
    a.output.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    print(len(rows), dict(counts))
