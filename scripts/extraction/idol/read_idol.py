"""Read Japanese Dialogic events from the effective Godot 4.3.1 Switch PCK."""
import argparse
from collections import Counter
import csv
from hashlib import md5, sha256
import io
import json
from pathlib import Path
import re
from struct import unpack_from


TITLE = '[NS-JP]アイドルと〇〇しちゃダメですか？'
def decode_known_label(raw, original):
    if raw != bytes([226, 4, 249, 254, 95, 187, 22, 106, 12, 254, 0]) or original != 13:
        raise ValueError('Unverified Smaz label or length')
    return b'image_holder\0'


PREFIX = 'res://dialogic_resources/translations/dialogic_'


def require(test, detail):
    if not test:
        raise ValueError(detail)


def resources(path):
    content = path.read_bytes()
    require(unpack_from('<4s5IQ', content) == (b'GDPC', 2, 4, 3, 1, 0, 544080), 'PCK header')
    count, = unpack_from('<I', content, 96)
    position = 100
    items = {}
    for index in range(count):
        length, = unpack_from('<I', content, position)
        position += 4
        name = content[position:position + length].rstrip(b'\0').decode()
        position += length
        offset, size, digest, flags = unpack_from('<QQ16sI', content, position)
        position += 36
        require(not flags and name not in items, (name, index))
        offset += 544080
        data = content[offset:offset + size]
        require(len(data) == size and md5(data).digest() == digest, name)
        items[name] = data
    require(count == 5044 and position <= 544080 and not any(content[position:544080]), 'PCK directory')
    return items, sha256(content).hexdigest()


def fnv(key, seed=0):
    value = seed or 0x1000193
    for byte in key.encode():
        value = ((value * 0x1000193) ^ byte) & 0xffffffff
    return value


class Japanese:
    def __init__(self, name, data):
        self.name = name
        self.entries = {}
        self.used = set()
        marker = b'OptimizedTranslation\0'
        position = data.index(marker, 110) + len(marker)
        require(data[:4] == b'RSRC' and unpack_from('<I', data, position)[0] == 5, name)
        position += 4
        arrays = {}
        for expected in [(3, 5), (4, 32), (5, 32), (6, 31)]:
            field, kind, length = unpack_from('<III', data, position)
            require((field, kind) == expected, (name, expected))
            position += 12
            if kind == 32:
                arrays[field] = unpack_from(f'<{length}I', data, position)
                position += 4 * length
            else:
                arrays[field] = data[position:position + length]
                if field == 6:
                    self.pool = position
                position += length
        require(arrays[3] == b'ja\0' and data[position + (-length % 4):] == b'\x07\0\0\0\x01\0\0\0RSRC', name)
        self.hashes, self.buckets = arrays[4], arrays[5]
        self.compressed = 0
        for bucket in self.hashes:
            if bucket == 0xffffffff:
                continue
            for slot in range(self.buckets[bucket]):
                start = bucket + 2 + slot * 4
                code, offset, size, original = self.buckets[start:start + 4]
                raw = arrays[6][offset:offset + size]
                require(len(raw) == size, name)
                if size != original:
                    self.compressed += 1
                    raw = decode_known_label(raw, original)
                require((bucket, code) not in self.entries, (name, bucket, code))
                self.entries[bucket, code] = (raw.removesuffix(b'\0').decode(), self.pool + offset, size)

    def lookup(self, key):
        bucket = self.hashes[fnv(key) % len(self.hashes)]
        require(bucket != 0xffffffff, (self.name, key))
        code = fnv(key, self.buckets[bucket + 1])
        self.used.add((bucket, code))
        return self.entries[bucket, code]

    def stats(self):
        unused = [entry for key, entry in self.entries.items() if key not in self.used and entry[0]]
        return dict(total=len(self.entries), used=len(self.used), compressed=self.compressed,
                    empty=sum(not item[0] for item in self.entries.values()), unused_nonempty=unused)


def defaults(project):
    values = {}
    for variable in ('avatar_family_name', 'avatar_first_name'):
        start = project.index(variable.encode()) + len(variable)
        start += -len(variable) % 4
        kind, size = unpack_from('<II', project, start)
        require(kind == 4 and size == 6, variable)
        values[variable] = project[start + 8:start + 8 + size].decode()
    return values


def expand(text, values):
    for key, value in values.items():
        text = text.replace('{' + key + '}', value)
    return text


def actors(items, table, values):
    results = {}
    for name, raw in items.items():
        if not name.endswith('.dch'):
            continue
        definition = raw.decode()
        identifier = re.search(r'"_translation_id": "([^"]+)"', definition)[1]
        label = re.search(r'"display_name": "([^"]*)"', definition)[1]
        key = f'Character/{identifier}/name'
        display, offset, size = table.lookup(key)
        require('"prefix": ""' in definition and '"suffix": ""' in definition, name)
        results[Path(name).stem] = dict(source=name, key=key, original=label, ja=display,
                                        offset=offset, size=size, speaker=expand(display, values))
    return results


def collect(path):
    items, digest = resources(path)
    values = defaults(items['res://project.binary'])
    tables = {name: Japanese(name, raw) for name, raw in items.items() if name.endswith('.ja.translation')}
    names = actors(items, tables[PREFIX + 'character_translations.ja.translation'], values)
    summary = dict(pck_sha256=digest, defaults=values, actors=names, scripts={}, excluded=[], differences=[])
    rows = []
    seen = set()
    for name, raw in sorted(items.items()):
        if not name.endswith('.dtl'):
            continue
        stem = Path(name).stem
        if not stem[0].isdigit():
            summary['excluded'].append(name)
            continue
        table = tables[PREFIX + stem + '_translation.ja.translation']
        stats = dict(sha256=sha256(raw).hexdigest(), table=table.name, first=len(rows) + 1, labels=[], jumps=[], commands=Counter())
        summary['scripts'][name] = stats
        voice = None
        label = None
        for number, original in enumerate(raw.decode().splitlines(), 1):
            line = original.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('[voice '):
                voice = dict(source_line=number, raw=line)
            if line.startswith('jump '):
                stats['jumps'].append([number, line])
            if ' #id:' not in line:
                stats['commands'][line.split()[0]] += 1
                continue
            event, identifier = line.rsplit(' #id:', 1)
            require(identifier not in seen, identifier)
            seen.add(identifier)
            if event.startswith('label '):
                label = event[6:]
                stats['labels'].append([number, label, identifier])
                continue
            actor = ''
            condition = ''
            kind = 'Text'
            if event.startswith('- '):
                kind = 'Choice'
                literal, _, condition = event[2:].partition(' | ')
            else:
                match = re.fullmatch(r'(\w+)(?:\s*\([^)]*\))?\s*:\s*(.*)', event)
                if match:
                    actor, literal = match.groups()
                else:
                    literal = event
            key = f'{kind}/{identifier}/text'
            translation, offset, size = table.lookup(key)
            require(translation, (name, identifier, 'empty'))
            if translation != literal:
                summary['differences'].append(identifier)
            speaker = names[actor]['speaker'] if actor else ''
            body = expand(translation, values).replace('\\:', ':').replace('[bgcolor="ff0000"]', '').replace('[/bgcolor]', '')
            require(not any(token in body for token in '{}[]\\\n\r\ufffd'), (identifier, body))
            role = 'choice' if kind == 'Choice' else 'narration'
            if speaker:
                role = 'comment' if actor == 'comment' else 'thought' if body.startswith('（') and body.endswith('）') else 'speech'
            wrapped = role == 'speech' and not (body.startswith('「') and body.endswith('」'))
            text = speaker + ('「' + body + '」' if wrapped else body)
            rows.append(dict(line=len(rows) + 1, source=name, source_line=number, event_id=identifier,
                             event_type=kind, label=label, raw=original, literal=literal, actor=actor, speaker=speaker,
                             voice=voice, condition=condition, table=table.name, key=key, offset=offset, size=size,
                             ja=translation, role=role, wrapped=wrapped, text=text))
            voice = None
        stats['last'] = len(rows)
    ui_name = 'res://scripts/extra/translations/extra_ui.ja.translation'
    ui = Japanese(ui_name, items[ui_name])
    for (bucket, code), (value, offset, size) in sorted(ui.entries.items(), key=lambda entry: (entry[1][0], entry[0])):
        key = f'{bucket}:{code}'
        rows.append(dict(line=len(rows) + 1, source=ui_name, source_line=0, event_id=key,
                         event_type='Menu', label='', raw='', literal=value, actor='', speaker='',
                         voice=None, condition='', table=ui_name, key=key, offset=offset, size=size,
                         ja=value, role='menu', wrapped=False, text=value))
    ui.used.update(ui.entries)
    summary['ui_table'] = ui.stats()
    tables[ui_name] = ui
    summary['tables'] = {key: table.stats() for key, table in tables.items()}
    summary['counts'] = Counter(row['role'] for row in rows)
    require(len(rows) == 2588 and len(seen) == 2692 and len(names) == 28, summary['counts'])
    return rows, summary


def build(path, folder):
    rows, summary = collect(path)
    counts = Counter()
    first = {}
    for row in rows:
        require(row['text'].strip(), row['event_id'])
        counts.update(row['text'])
        for char in row['text']:
            first.setdefault(char, (row['line'], row['source'], row['source_line'], row['event_id']))
    raw = ''.join(row['text'] + '\n' for row in rows).encode('utf-8-sig')
    digest = sha256(raw).hexdigest()
    summary.update(lines=len(rows), txt_sha256=digest, distinct=len(counts), characters=counts.total())
    ledger = io.StringIO(newline='')
    writer = csv.writer(ledger, lineterminator='\n')
    writer.writerow(['字符', '码位', '次数', '首次TXT行', '时间线', '源行', '事件ID', 'TXT_SHA256'])
    for char in sorted(counts):
        writer.writerow([char, f'U+{ord(char):04X}', counts[char], *first[char], digest])
    mapping = ''.join(json.dumps(dict(row, txt_sha256=digest), ensure_ascii=False) + '\n' for row in rows)
    outputs = {'.txt': raw, '_映射.jsonl': mapping.encode(), '_字符台账.csv': ledger.getvalue().encode('utf-8-sig'),
               '_结构.json': (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode()}
    folder.mkdir(exist_ok=False)
    for suffix, content in outputs.items():
        with (folder / (TITLE + suffix)).open('xb') as stream:
            stream.write(content)
        print(suffix, len(content), sha256(content).hexdigest())
    print(summary['counts'], counts.total(), len(counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pck', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    build(args.pck, args.destination)
