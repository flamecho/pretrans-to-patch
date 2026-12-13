"""Audit the original LucaSystem PAK, the translation coverage, and font tables."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import re
from prepare_bws_translation import translation_table, norm
import yamiiro_extract as yami

def u16(raw, off):
    return struct.unpack_from('<H', raw, off)[0]

def u32(raw, off):
    return struct.unpack_from('<I', raw, off)[0]

def pak(raw):
    header, count, first_id, block = struct.unpack_from('<4I', raw)
    assert block in (4, 2048) and header % block == 0 and (0 < count <= 65536)
    start, = [i for i in range(32, min(header, 96), 4) if u32(raw, i) == header // block and i + count * 8 <= header]
    entries = []
    last = header
    for off, size in struct.iter_unpack('<II', raw[start:start + count * 8]):
        off *= block
        assert last <= off <= off + size <= len(raw)
        last = off + size
        entries.append((off, size))
    names = []
    p = u32(raw, start - 4)
    assert start + count * 8 <= p < header
    for off, _ in entries:
        stop = raw.index(0, p, header)
        names.append(raw[p:stop].decode('utf-8'))
        p = stop + 1
    return {'header': header, 'block': block, 'table': start, 'first_id': first_id, 'entries': entries, 'names': names}

def events(raw, directory):
    messages = []
    options = []
    for scene, (offset, length) in enumerate(directory['entries']):
        end = offset + length
        start = offset
        while (start := raw.find(b'$\x03', start, end)) != -1:
            at = start + 10
            if at < end:
                n = u16(raw, start + 8)
                text = yami.read_str(raw, at, n, end) if 1 <= n <= 900 else None
                if text is not None:
                    tail = at + 2 * n + 2
                    assert tail + 4 <= end and raw[tail + 1] == 0 and (raw[tail] in (3, 11))
                    messages.append({'scene': scene, 'offset': start, 'text_offset': at, 'text': text, 'mark': raw[tail], 'end': tail + 4})
            start += 2
        start = offset
        while (start := raw.find(b'\x00@', start, end)) != -1:
            if start + 6 <= end:
                n = u16(raw, start + 2)
                text = yami.read_str(raw, start + 4, n, end) if 2 <= n <= 900 else None
                if text is not None and '$d' in text and any(('\u3040' <= c <= 'ヿ' for c in text)) and (not text.startswith('プロローグから始める')):
                    options.append({'scene': scene, 'offset': start, 'text_offset': start + 4, 'text': text, 'end': start + 6 + n * 2})
            start += 2
    options = [o for o in options if not any((m['offset'] <= o['offset'] < m['end'] for m in messages))]
    assert len(messages) == 25139 and len(options) == 29
    return (messages, options)

def font_files(work):
    root = work / 'resources/font_switch_1920'
    info = {}
    for p in sorted(root.glob('*.PAK')):
        raw = p.read_bytes()
        directory = pak(raw)
        tmp = []
        for (offset, length), name in zip(directory['entries'], directory['names']):
            if p.stem == 'FONT__INFO':
                size, cell, count = struct.unpack_from('<3H', raw, offset)
                head = 6
                if count == 100:
                    count = u16(raw, offset + 6)
                    head = 8
                assert length == head + 3 * count + 4 * 65536
                tmp.append({'name': name, 'size': size, 'cell': cell, 'glyphs': count})
            else:
                assert raw[offset:offset + 4] in {b'CZ2\x00', b'CZ4\x00', b'CZ3\x00'}
                header = u32(raw, offset + 4)
                w, h, depth = struct.unpack_from('<HHB', raw, offset + 8)
                tmp.append({'name': name, 'codec': raw[offset:offset + 3].decode('ascii'), 'head': header, 'width': w, 'height': h, 'depth': depth})
        info[p.name] = tmp
    return info

def instructions(data):
    pos = 0
    while pos < len(data):
        size = u16(data, pos)
        assert size >= 4 and pos + size <= len(data)
        yield (pos, size, data[pos + 2], data[pos + 3])
        pos += size + 1 & ~1
    assert pos == len(data)

def keyword_records(raw, directory):
    idx = directory['names'].index('_keyword')
    offset, length = directory['entries'][idx]
    entry = raw[offset:offset + length]
    result = []
    for pos, size, op, flags in instructions(entry):
        if (op, flags) != (124, 1) or u16(entry, pos + 6) != 5:
            continue
        fields = []
        p = pos + 10
        while p < pos + size:
            n, = struct.unpack_from('<h', entry, p)
            assert n < 0 and p + 2 - n + 1 <= pos + size, (hex(pos), size, p, n)
            value = entry[p + 2:p + 2 - n].decode('utf-8')
            p += 3 - n
            assert entry[p - 1] == 0
            fields.append(value)
        assert len(fields) == 3, (hex(pos), fields)
        result.append({'scene': idx, 'offset': offset + pos, 'id': u16(entry, pos + 8), 'term': fields[0], 'category': fields[1], 'description': fields[2]})
    return result

def audit(work, db):
    source = work / 'resources/SCRIPT.PAK'
    raw = source.read_bytes()
    directory = pak(raw)
    messages, options = events(raw, directory)
    tx, nx = translation_table(db)
    counts = Counter()
    unmatched = []

    def align(source, kind, row):
        exact = tx.get(source, set())
        vals = exact or nx.get(norm(source), set())
        status = ('exact' if exact else 'normalized') if len(vals) == 1 else 'missing' if not vals else 'ambiguous'
        counts[kind + '_' + status] += 1
        if not vals or len(vals) != 1:
            unmatched.append({'kind': kind, 'offset': row['offset'], 'source': source, 'values': sorted(vals)})
        return next(iter(vals)) if len(vals) == 1 else None
    bundle = []
    pages = []
    pending = []
    for row in messages:
        source = yami.clean(yami.strip_name(row['text']))
        assert source
        row['translation'] = align(source, 'segment', row)
        bundle.append(row)
        pending.append(row)
        if row['mark'] == 11:
            if len(pending) > 1:
                joined = ''.join((yami.clean(yami.strip_name(m['text'])) for m in pending))
                pages.append({'offset': pending[0]['offset'], 'segments': [m['offset'] for m in pending], 'translation': align(joined, 'page', pending[0])})
            pending = []
    assert not pending and len(pages) == 399
    for row in options:
        row['translations'] = [align(yami.clean(yami.COND.sub('', s).strip()), 'choice', row) for s in row['text'].split('$d') if yami.clean(yami.COND.sub('', s).strip())]
    dictionary = []
    for row in keyword_records(raw, directory):
        word = row['term']
        description = row['description']
        category = row['category']
        keys = [f'【{word}】{description}', f'{word}{category}{description}', description]
        matches = set().union(*(tx.get(k, set()) or nx.get(norm(k), set()) for k in keys))
        if len(matches) == 1:
            row['translation'] = next(iter(matches))
            counts['keyword_matched'] += 1
        else:
            row['translation'] = None
            counts['keyword_missing' if not matches else 'keyword_ambiguous'] += 1
        dictionary.append(row)
    fonts = font_files(work)
    result = {'counts': dict(counts), 'unmatched': unmatched, 'scenes': len(directory['entries']), 'script_sha256': hashlib.sha256(raw).hexdigest(), 'database_sha256': hashlib.sha256(db.read_bytes()).hexdigest(), 'font': fonts}
    for filename, value in (('translation_audit.json', result), ('text_positions.json', {'segments': bundle, 'pages': pages, 'choices': options, 'keywords': dictionary})):
        (work / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('coverage', dict(counts), 'scenes', result['scenes'], 'unmatched', len(unmatched), unmatched[:8], flush=True)
    print('fonts', [(name, len(rows), rows[:2]) for name, rows in fonts.items()], flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_6d0ae6a6c3')).glob('*闇色の魔珠*.zip')
    audit(a.work, db)
