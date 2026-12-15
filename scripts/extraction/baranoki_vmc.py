"""Read and verify ULJM05802 script messages directly from an ISO."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import unicodedata

from afs_vmc import load_iso, pk_entries


ISO_HASH = 'df9e36aa4765b13ab28d5b5bb727cf401183bf30818669a52f290f209b50b417'
SUBMIT = (3, 0x22220001, 0, 20, 4)
PATTERN = re.compile(struct.pack('<4I', 3, 18, 0, 3) + b'(.{4})' + struct.pack('<2I', 0, 3)
                     + b'(.{4})' + struct.pack('<8I', 2, 18, 3, *SUBMIT), re.DOTALL)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exclude(script, number):
    if script == 'op_bg_test':
        return 'test'
    if script == 'ed':
        return 'trial_notice'
    if script == 'op' and number == 908:
        return 'opening_prompt'
    return None


def display(raw):
    text = raw.decode('cp932')
    name, *parts, trailing = text.split('\r\n')
    assert trailing == '' and parts and all(part.strip() for part in parts)
    speaker = name if name.strip() else ''
    body = parts[0] + ''.join(part[1:] if part.startswith(('　', ' ')) and not part.startswith('　　')
                              else part for part in parts[1:])
    if speaker:
        assert {'「': '」', '『': '』', '（': '）'}[body[0]] == body[-1]
    return speaker, speaker + body


def extract(path):
    resources, directories, scripts = load_iso(path)
    order = resources['project.txt'].decode('cp932').splitlines()
    assert len(order) == len(scripts) == 28 and set(order) == set(scripts)
    members = list(pk_entries(resources['vmc.pk']))
    assert len(members) == 56 and {name for name, offset, blob in members} == {
        script + suffix for script in order for suffix in ('.lst', '.vmc.zp')}
    assert [len(group) for group in directories.values()] == [2594, 15204]
    audio = {name.split(b'.')[0].lower() for index, name, pos, size in directories['afs02.afs']}
    stats = Counter()
    rows = []
    for script in order:
        code = scripts[script]
        words = list(memoryview(code).cast('I'))
        refs = [index for index in range(2, len(words) - 2) if words[index] == 3 and words[index+2] == 2]
        pool = sorted({(words[index+1] + 2) * 4 for index in refs})
        limit = pool[0] // 4 if pool else len(words)
        assert limit > words[0] and words[limit-1] == 19
        assert all(index + 5 <= limit for index in refs)
        stats['pool'] += len(pool)
        for offset, next_offset in zip(pool, pool[1:] + [len(code)]):
            end = code.index(0, offset)
            assert (end + 4) & ~3 == next_offset and not any(code[end:next_offset])
            code[offset:end].decode('cp932')
        by_id = {}
        pending = []
        for index in refs:
            addr = (words[index+1] + 2) * 4
            raw = code[addr:code.index(0, addr)]
            action = words[index-2]
            assert words[index-3:index] == [3, action, 0] and words[index+3] == 18
            if words[index+4] == 2:
                if action == 3:
                    assert raw.lower() in audio
                    pending.append([index, raw.decode('ascii')])
                    stats['voice'] += 1
                else:
                    assert action == 27 and raw.decode('ascii') in set(order) | {'scene'}
                    stats['script_ref'] += 1
                continue
            assert words[index+4] == 3
            if words[index-6:index-3] == [3, 9, 0]:
                assert raw.startswith((b'ta', b'bg', b'ev'))
                stats['art'] += 1
                continue
            assert words[index-6:index-3] == [3, 18, 0] and tuple(words[index+5:index+10]) == SUBMIT
            reason = exclude(script, action)
            if reason:
                stats[reason] += 1
            else:
                assert action not in by_id
                speaker, text = display(raw)
                by_id[action] = dict(script=script, message_id=action, instruction_byte=(index-6)*4,
                                     pool_byte=addr, raw_cp932=raw.hex(), name=speaker,
                                     preceding_voice_refs=pending, text=text)
                stats['soft'] += raw.count(b'\r\n') - 2
            pending = []
        assert not pending
        if script[:1].isdigit() or script == 'special':
            assert sorted(by_id) == list(range(1, len(by_id) + 1))
        rows.extend(by_id[number] for number in sorted(by_id))
    for number, row in enumerate(rows, 1):
        row['line'] = number
    assert len(rows) == 31513 and stats['pool'] == 46891
    return rows, stats


def verify(path, output, mapping):
    resources, directories, scripts = load_iso(path)
    expected = {}
    omitted = Counter()
    for script in resources['project.txt'].decode('cp932').splitlines():
        code = scripts[script]
        occurrences = list(PATTERN.finditer(code))
        assert len(occurrences) == code.count(struct.pack('<5I', *SUBMIT))
        block = {}
        for match in occurrences:
            assert match.start() % 4 == 0
            number = int.from_bytes(match[1], 'little')
            pos = 8 + 4 * int.from_bytes(match[2], 'little')
            raw = code[pos:code.index(0, pos)]
            if script in ('op_bg_test', 'ed') or (script == 'op' and number == 908):
                omitted[script] += 1
                continue
            name, text = raw.decode('cp932').split('\r\n', 1)
            assert text.endswith('\r\n') and number not in block
            body = re.sub(r'\r\n[ 　](?!　)', '', text[:-2]).replace('\r\n', '')
            block[number] = (match.start(), pos, raw.hex(), name.strip(), name.strip() + body)
        for number in sorted(block):
            expected[script, number] = block[number]
    assert omitted == {'op_bg_test': 711, 'ed': 2, 'op': 1}
    assert output.startswith(b'\xef\xbb\xbf') and output.endswith(b'\n') and b'\r' not in output
    lines = output.decode('utf-8-sig').splitlines()
    assert len(lines) == len(expected) == 31513
    for index, (line, record, key) in enumerate(zip(lines, mapping.splitlines(), expected, strict=True), 1):
        row = json.loads(record)
        assert (row['script'], row['message_id']) == key and row['line'] == index and line == row['text']
        assert (row['instruction_byte'], row['pool_byte'], row['raw_cp932'], row['name'], line) == expected[key]
        assert line.strip() and all(not unicodedata.category(char).startswith('C') and char != '\ufffd' for char in line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso', type=Path)
    parser.add_argument('--txt', type=Path)
    parser.add_argument('--mapping', type=Path)
    args = parser.parse_args()
    if not __debug__ or bool(args.txt) != bool(args.mapping):
        parser.error('Enable assertions and supply both output paths or neither')
    with args.iso.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != ISO_HASH:
            parser.error('Unverified ISO version')
    rows, stats = extract(args.iso)
    output = ''.join(row['text'] + '\n' for row in rows).encode('utf-8-sig')
    mapping = ''.join(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in rows).encode('utf8')
    verify(args.iso, output, mapping)
    if args.txt:
        if args.txt.resolve() == args.mapping.resolve() or args.txt.exists() or args.mapping.exists():
            parser.error('Choose two distinct unused output paths')
        for target, data in ((args.txt, output), (args.mapping, mapping)):
            with target.open('xb') as stream:
                stream.write(data)
            assert target.read_bytes() == data
    print(stats)
    print('TXT', sha(output), len(output), 'mapping', sha(mapping), len(mapping))
    print('rows', len(rows), 'names', len({row['name'] for row in rows if row['name']}),
          'named', sum(bool(row['name']) for row in rows), 'characters', sum(len(row['text']) for row in rows))
    print([(row['line'], row['script']) for index, row in enumerate(rows)
           if not index or row['script'] != rows[index-1]['script']])


if __name__ == '__main__':
    main()
