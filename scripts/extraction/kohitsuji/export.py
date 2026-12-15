"""Build a reading view and source evidence for SLPM_665.82 from an ISO9660 image."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from struct import unpack_from
import unicodedata

from disc import entries, ZIP_NAME


TITLE = Path(ZIP_NAME).stem
SCRIPT = '8175b92c85116312012602a0fa5eca323e094f4bb25e638da3b18a78ab331794'


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def members(image):
    sector, size = entries(image)['UNION/SCRIPT.UNI']
    with image.open('rb') as stream:
        stream.seek(2048 * sector)
        archive = stream.read(size)
    require(sha256(archive).hexdigest() == SCRIPT, 'unexpected edition')
    magic, version, count, index, base = unpack_from('<4s4I', archive)
    require((magic, version, count, index, base) == (b'UNI2', 65536, 164, 1, 3), 'UNI2')
    cursor = base * 2048
    for slot in range(count):
        number, relative, sectors, length = unpack_from('<4I', archive, index * 2048 + 16 * slot)
        require(cursor == (base + relative) * 2048 and sectors == (length + 2047) // 2048, slot)
        block = archive[cursor:cursor + length]
        start = cursor
        cursor += sectors * 2048
        require(not any(archive[start + length:cursor]), number)
        require(block.startswith(b'STCM2 File Make By Minku 07.0'), number)
        yield number, block, dict(slot=slot, start=start, iso_offset=sector * 2048 + start,
                                  sectors=sectors, size=length, sha256=sha256(block).hexdigest())
    require(cursor == size, 'UNI2 tail')


def instructions(block, info):
    table, count = unpack_from('<2I', block, 32)
    end = table - 12
    require(block[end:table] == b'EXPORT_DATA\0', 'exports')
    pos = block.index(b'CODE_START_\0') + 12
    info.update(code_start=pos, code_end=end, exports=[])
    rows = []
    while pos < end:
        flag, op, argc, width = unpack_from('<4I', block, pos)
        require(16 + 12 * argc <= width <= end - pos and width % 4 == 0, pos)
        args = [unpack_from('<3I', block, pos + 16 + index * 12) for index in range(argc)]
        row = dict(offset=pos, op=op, flag=flag, size=width, args=args)
        if not flag and op in (275, 280, 282, 292):
            pointer = args[0][0]
            require(pointer == pos + 16 + argc * 12, pos)
            kind, words, tag, size = unpack_from('<4I', block, pointer)
            require((kind, tag, size) == (0, 1, words * 4) and pointer + 16 + size <= pos + width, pos)
            raw, terminator, padding = block[pointer + 16:pointer + 16 + size].partition(b'\0')
            require(terminator and not any(padding) and raw, pos)
            row.update(raw=raw.decode('cp932'), hex=raw.hex(), data_offset=pointer + 16, capacity=size)
            if pointer + 16 + size != pos + width:
                row['extra'] = block[pointer + 16 + size:pos + width].hex()
        rows.append(row)
        pos += width
    offsets = {row['offset'] for row in rows}
    for index in range(count):
        kind, label, target = unpack_from('<I32sI', block, table + index * 40)
        require(target in offsets, (index, target))
        info['exports'].append([kind, label.partition(b'\0')[0].decode('cp932'), target])
    tail = block[table + count * 40:]
    require(len(tail) < 16 and not any(tail), 'export padding')
    info['commands'] = len(rows)
    return rows


def extract(image):
    records = []
    structure = dict(script_sha256=SCRIPT, members={}, spacers=[], chapters=[], other_waits=[], exceptional_quotes=[])
    prior = {}
    counts = Counter()
    boundaries = Counter()
    for number, block, info in members(image):
        require(number not in structure['members'], number)
        structure['members'][number] = info
        rows = instructions(block, info)
        counts['commands'] += len(rows)
        start = len(records)
        position = 0
        while position < len(rows):
            item = rows[position]
            op = item['op']
            if op == 292:
                structure['chapters'].append(dict(member=number, **item))
            if op == 281:
                counts['waits'] += 1
                if not position or rows[position - 1]['op'] != 280:
                    structure['other_waits'].append([number, item['offset'], rows[position - 1]['op'] if position else None])
            if op == 282:
                require(rows[position + 1]['op'] == 280, (number, position))
                counts['speakers'] += 1
            if op not in (275, 280):
                position += 1
                continue
            begin = position
            position += 1
            message = op == 280
            if message:
                while position < len(rows) and rows[position]['op'] == 280:
                    position += 1
                require(position < len(rows), (number, 'open message'))
            parts = rows[begin:position]
            text = ''.join(field['raw'] for field in parts)
            row = dict(id=len(records) + 1, member=number, kind='message' if message else 'choice',
                       parts=parts, speaker='')
            if message:
                counts['fragments'] += len(parts)
                following = rows[position]
                boundaries[following['op']] += 1
                row['boundary'] = [following['op'], following['offset']]
                if following['op'] != 281:
                    row['context'] = [[cmd['offset'], cmd['op'], cmd['args']] for cmd in rows[position:position + 4]]
                if not text.strip():
                    require(text == '　' and rows[begin - 1]['op'] == 300 and following['op'] == 281, (number, begin))
                    row.pop('id')
                    structure['spacers'].append(row)
                    continue
                for marker in ('#Pos[10,20]', '#Pos[0,20]'):
                    counts['position'] += text.count(marker)
                    text = text.replace(marker, '')
                if begin and rows[begin - 1]['op'] == 282:
                    row['name_field'] = rows[begin - 1]
                    voice_index = begin - 2
                    while voice_index >= 0 and rows[voice_index]['op'] in (296, 335, 361):
                        voice_index -= 1
                    require(voice_index >= 0 and rows[voice_index]['op'] == 334, (number, begin))
                    row['voice'] = rows[voice_index]
                    if voice_index < begin - 2:
                        row['intervening'] = rows[voice_index + 1:begin - 1]
                    row['speaker'] = row['name_field']['raw']
                require(bool(row['speaker']) == text.startswith('「'), (number, begin, 'speaker'))
                if text.count('「') != text.count('」'):
                    structure['exceptional_quotes'].append([row['id'], number, item['offset']])
            else:
                if text.startswith('１．'):
                    counts['groups'] += 1
                row['choice_group'] = counts['groups']
            row['text'] = row['speaker'] + text
            if number < 500:
                prior.setdefault(row['text'], row['id'])
            elif row['text'] in prior:
                row['same_as_earlier'] = prior[row['text']]
                counts['later_matches'] += 1
            counts[row['kind']] += 1
            records.append(row)
        info['output_count'] = len(records) - start
        if info['output_count']:
            info['first_row'] = start + 1
    require(boundaries == Counter({281: 13365, 275: 138, 362: 123, 361: 10, 331: 1, 351: 1, 363: 1}), boundaries)
    require(counts['fragments'] == 22137 and counts['message'] == 13594 and counts['choice'] == 382, counts)
    require(len(structure['spacers']) == 45 and counts['speakers'] == 8131 and counts['groups'] == 139, counts)
    structure.update(counts=counts, boundaries=boundaries)
    return records, structure


def build(image, destination):
    records, structure = extract(image)
    counts = Counter()
    first = {}
    for row in records:
        require(row['text'].strip(), row['id'])
        counts.update(row['text'])
        for char in row['text']:
            require(ord(char) >= 128 and char != '\ufffd' and unicodedata.category(char)[0] != 'C', (row['id'], char))
            first.setdefault(char, [row['id'], row['member'], row['parts'][0]['offset']])
    text = ''.join(row['text'] + '\n' for row in records).encode('utf-8-sig')
    digest = sha256(text).hexdigest()
    structure.update(txt_sha256=digest, lines=len(records), characters=counts.total(), distinct=len(counts))
    ledger = io.StringIO(newline='')
    writer = csv.writer(ledger, lineterminator='\n')
    writer.writerow(['字符', '码位', '次数', '首次TXT行', '脚本编号', '该行首指令偏移', 'TXT_SHA256'])
    for char in sorted(counts):
        writer.writerow([char, f'U+{ord(char):04X}', counts[char], *first[char], digest])
    mapping = ''.join(json.dumps(dict(row, txt_sha256=digest), ensure_ascii=False, separators=(',', ':')) + '\n' for row in records)
    outputs = {'.txt':text, '_映射.jsonl':mapping.encode(), '_字符台账.csv':ledger.getvalue().encode('utf-8-sig'),
               '_结构.json':(json.dumps(structure, ensure_ascii=False, indent=2) + '\n').encode()}
    destination.mkdir(exist_ok=False)
    for suffix, payload in outputs.items():
        with (destination / (TITLE + suffix)).open('xb') as stream:
            stream.write(payload)
        print(suffix, len(payload), sha256(payload).hexdigest())
    print(structure['counts'], counts.total(), len(counts), structure['exceptional_quotes'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('destination', type=Path)
    options = parser.parse_args()
    build(options.image, options.destination)
