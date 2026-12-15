"""Audit the effective Japanese Switch PCK, optionally against a reading TXT and JSONL map."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import struct


PCK_SHA256 = 'b4d75371c2ae3c8b39d5f0c0d590a0e8abe315ec035f4a5d9c1ea2492f96affc'
TABLE_ROOT = 'res://dialogic_resources/translations/dialogic_'
TIMELINE = re.compile(r'res://dialogic_resources/timelines/converted_dtl/(\d[^/]*)\.dtl')
UI_TABLE = 'res://scripts/extra/translations/extra_ui.ja.translation'


def check(condition, context):
    if not condition:
        raise ValueError(context)


def uint(stream):
    return int.from_bytes(read_exact(stream, 4), 'little')


def read_exact(stream, size):
    data = stream.read(size)
    check(len(data) == size, ('short read', stream.tell(), size))
    return data


def selected(pck):
    with pck.open('rb') as stream:
        check(hashlib.file_digest(stream, 'sha256').hexdigest() == PCK_SHA256, 'PCK edition')
        stream.seek(0)
        check(stream.read(4) == b'GDPC' and [uint(stream) for _ in range(5)] == [2, 4, 3, 1, 0], 'GDPC')
        base = int.from_bytes(read_exact(stream, 8), 'little')
        stream.seek(96)
        count = uint(stream)
        check(count == 5044, 'PCK count')
        index = {}
        for _ in range(count):
            name = read_exact(stream, uint(stream)).rstrip(b'\0').decode('utf-8')
            relative, size, digest, flags = struct.unpack('<QQ16sI', read_exact(stream, 36))
            check(name not in index and flags == 0, name)
            index[name] = (base + relative, size, digest)
        check(stream.tell() <= base and not any(stream.read(base - stream.tell())), 'directory padding')
        for name, (position, size, digest) in index.items():
            if name != 'res://project.binary' and not name.endswith(('.dch', '.ja.translation', '.dtl')):
                continue
            stream.seek(position)
            data = read_exact(stream, size)
            check(hashlib.md5(data).digest() == digest, ('member MD5', name))
            yield name, data


def hash_key(key, seed=0):
    result = seed or 16777619
    for value in key.encode('ascii'):
        result = (result * 16777619 & 0xffffffff) ^ value
    return result


def unpack_value(raw, original):
    if len(raw) != original:
        tokens = {226: b'im', 4: b'a', 249: b'ge', 187: b'ho', 22: b'l', 106: b'de', 12: b'r'}
        data = io.BytesIO(raw)
        decoded = bytearray()
        while token := data.read(1):
            decoded.extend(read_exact(data, 1) if token == b'\xfe' else tokens[token[0]])
        check(len(decoded) == original and decoded == b'image_holder\0', 'unexpected compressed label')
        raw = bytes(decoded)
    check(raw.endswith(b'\0') and b'\0' not in raw[:-1], 'translation terminator')
    return raw[:-1].decode('utf-8')


class Table:
    def __init__(self, data):
        stream = io.BytesIO(data)
        check(stream.read(4) == b'RSRC', 'resource header')
        stream.seek(24)
        resource_type = read_exact(stream, uint(stream))
        check(resource_type == b'OptimizedTranslation\0', 'resource type')
        stream.seek(113)
        fields = [read_exact(stream, uint(stream)).rstrip(b'\0') for _ in range(uint(stream))]
        check(uint(stream) == 0 and uint(stream) == 1, 'dependencies')
        stream.seek(uint(stream), 1)
        start = int.from_bytes(read_exact(stream, 8), 'little')
        check(start == stream.tell() and read_exact(stream, uint(stream)) == resource_type, 'resource offset')
        props = {}
        for _ in range(uint(stream)):
            field = fields[uint(stream)]
            kind = uint(stream)
            if kind == 1:
                check(field == b'script', field)
                continue
            count = uint(stream)
            if kind == 32:
                props[field] = [uint(stream) for _ in range(count)]
            else:
                check(kind in (5, 31), (field, kind))
                props[field] = read_exact(stream, count)
                if kind == 31:
                    check(not any(read_exact(stream, -count % 4)), 'pool padding')
        check(stream.read() == b'RSRC' and props[b'locale'] == b'ja\0', 'locale or resource end')
        self.hashes = props[b'hash_table']
        self.buckets = props[b'bucket_table']
        pool = props[b'strings']
        self.values = {}
        self.used = set()
        for bucket in self.hashes:
            if bucket == 0xffffffff:
                continue
            for index in range(self.buckets[bucket]):
                pos = bucket + 2 + 4 * index
                code, offset, size, original = self.buckets[pos:pos + 4]
                check(offset + size <= len(pool) and (bucket, code) not in self.values, 'bucket entry')
                self.values[bucket, code] = unpack_value(pool[offset:offset + size], original)

    def lookup(self, key):
        bucket = self.hashes[hash_key(key) % len(self.hashes)]
        check(bucket != 0xffffffff, key)
        location = bucket, hash_key(key, self.buckets[bucket + 1])
        check(location not in self.used and self.values.get(location), key)
        self.used.add(location)
        return self.values[location]

    def check_used(self):
        check(self.used == {key for key, value in self.values.items() if value}, 'unconsumed Japanese value')


def expand(value):
    return value.replace('{avatar_family_name}', '相田').replace('{avatar_first_name}', '芽衣')


def reconstruct(pck):
    files = dict(selected(pck))
    project = files['res://project.binary']
    variables = project.index(b'dialogic/variables')
    for key, value in [(b'avatar_family_name', '相田'), (b'avatar_first_name', '芽衣')]:
        field = struct.pack('<I', len(key)) + key + bytes(-len(key) % 4) + struct.pack('<II', 4, 6) + value.encode()
        check(field in project[variables:variables + 604], key)
    labels = Table(files[TABLE_ROOT + 'character_translations.ja.translation'])
    actors = {}
    for name, data in files.items():
        if name.endswith('.dch'):
            properties = dict(re.findall(r'"(_translation_id|prefix|suffix)"\s*:\s*"([^"]*)"', data.decode()))
            check(properties['prefix'] == properties['suffix'] == '', name)
            actors[Path(name).stem] = expand(labels.lookup('Character/' + properties['_translation_id'] + '/name'))
    labels.check_used()
    check(len(actors) == 28 and actors['avatar'] == '芽衣' and actors['issa_ranmaru'] == '一颯・蘭丸', 'names')
    counts = Counter()
    seen = set()
    events = []
    for name in sorted(files):
        timeline = TIMELINE.fullmatch(name)
        if not timeline:
            continue
        counts['timelines'] += 1
        table = Table(files[TABLE_ROOT + timeline[1] + '_translation.ja.translation'])
        for number, raw in enumerate(files[name].decode('utf-8').splitlines(), 1):
            if '#id:' not in raw:
                continue
            match = re.fullmatch(r'\s*(.+?)\s+#id:([0-9a-f]+)\s*', raw)
            check(match and match[2] not in seen, (name, number))
            event, identifier = match.groups()
            seen.add(identifier)
            if event.startswith('label '):
                counts['labels'] += 1
                continue
            kind = 'Choice' if event.startswith('- ') else 'Text'
            counts[kind] += 1
            actor = re.match(r'([a-z_]+)(?: +\([^)]*\))?\s*:', event)
            speaker = actors[actor[1]] if actor else ''
            original = table.lookup(f'{kind}/{identifier}/text')
            body = re.sub(r'\[bgcolor="ff0000"\](.*?)\[/bgcolor\]', r'\1', expand(original)).replace('\\:', ':')
            check(body.strip() and not re.search(r'[\[\]{}\r\n\\\ufffd]', body), identifier)
            _, separator, condition = event[2:].partition(' | ') if kind == 'Choice' else ('', '', '')
            role = 'choice' if kind == 'Choice' else 'comment' if actor and actor[1] == 'comment' else 'thought' if speaker and body.startswith('（') and body.endswith('）') else 'speech' if speaker else 'narration'
            wrapped = role == 'speech' and not (body.startswith('「') and body.endswith('」'))
            expected_text = speaker + ('「' + body + '」' if wrapped else body)
            events.append((dict(line=len(events) + 1, source=name, source_line=number, event_id=identifier,
                                event_type=kind, speaker=speaker, ja=original, role=role,
                                condition=condition if separator else '', text=expected_text), body))
        table.check_used()
    ui = Table(files[UI_TABLE])
    menu = sorted(((value, bucket, code) for (bucket, code), value in ui.values.items() if value))
    for value, bucket, code in menu:
        events.append((dict(line=len(events) + 1, source=UI_TABLE, source_line=0,
                            event_id=f'{bucket}:{code}', event_type='Menu', speaker='', ja=value,
                            role='menu', condition='', text=value), value))
    ui.used.update(ui.values)
    ui.check_used()
    check(counts == Counter(timelines=37, labels=132, Text=2378, Choice=182), counts)
    check(len(seen) == 2692 and len(events) == 2588, 'event totals')
    return events, counts


def verify(pck, txt=None, mapping=None):
    events, counts = reconstruct(pck)
    result = dict(pck_sha256=PCK_SHA256, lines=len(events), counts=counts)
    if txt is None and mapping is None:
        return result
    check(txt is not None and mapping is not None, 'supply TXT and JSONL together')
    raw = txt.read_bytes()
    lines = raw.decode('utf-8-sig').splitlines()
    digest = hashlib.sha256(raw).hexdigest()
    serialized = mapping.read_bytes()
    records = serialized.decode('utf-8-sig').splitlines()
    check(raw == ('\n'.join(lines) + '\n').encode('utf-8-sig'), 'TXT encoding or line breaks')
    check(len(lines) == len(records) == len(events), (len(lines), len(records)))
    for (expected, body), line, record in zip(events, lines, records, strict=True):
        item = json.loads(record)
        for key, value in expected.items():
            check(item[key] == value, (expected['line'], key))
        check(line == item['text'] == expected['text'] and item.get('txt_sha256', digest) == digest,
              (expected['line'], expected['event_id']))
    result.update(txt_sha256=digest, map_sha256=hashlib.sha256(serialized).hexdigest())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pck', type=Path)
    parser.add_argument('txt', type=Path, nargs='?')
    parser.add_argument('mapping', type=Path, nargs='?')
    options = parser.parse_args()
    print(json.dumps(verify(options.pck, options.txt, options.mapping), ensure_ascii=False))
