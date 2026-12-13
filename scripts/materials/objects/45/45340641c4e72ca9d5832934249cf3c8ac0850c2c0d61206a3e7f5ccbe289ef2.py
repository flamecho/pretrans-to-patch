# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Princess Nightmare PC text directly from SWF 8 / AVM1 initializers.

No Flash runtime or decompiler is required. Keeps every route record, joins
in-box CR/LF, associates visible name fields, includes chapter title cards and
the item descriptions. Source strings are decoded strictly as UTF-8.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import struct
import zlib

def load_swf(path):
    raw = Path(path).read_bytes()
    if raw[:3] == b'CWS':
        dec = zlib.decompressobj()
        body = dec.decompress(raw[8:]) + dec.flush()
        assert dec.eof and (not dec.unused_data), 'compressed SWF does not close'
        data = b'FWS' + raw[3:8] + body
    else:
        assert raw[:3] == b'FWS', 'unsupported SWF signature'
        data = raw
    assert len(data) == struct.unpack_from('<I', data, 4)[0]
    return data

def action_blocks(data):
    p = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    frame = 1
    while p + 2 <= len(data):
        header, = struct.unpack_from('<H', data, p)
        p += 2
        code, size = (header >> 6, header & 63)
        if size == 63:
            size, = struct.unpack_from('<I', data, p)
            p += 4
        assert p + size <= len(data)
        if code == 12:
            yield (frame, p, data[p:p + size])
        elif code == 1:
            frame += 1
        p += size
        if code == 0:
            assert p == len(data), 'trailing SWF data'
            return
    raise ValueError('SWF End tag missing')

def read_actions(block):
    p = 0
    pool = []
    while p < len(block):
        off = p
        op = block[p]
        p += 1
        if op == 0:
            assert p == len(block), 'trailing actions'
            return
        size = 0
        if op >= 128:
            size, = struct.unpack_from('<H', block, p)
            p += 2
        data = block[p:p + size]
        assert len(data) == size
        p += size
        value = data
        if op == 136:
            count, = struct.unpack_from('<H', data)
            assert data[-1:] == b'\x00'
            pool = [s.decode('utf-8') for s in data[2:-1].split(b'\x00')]
            assert len(pool) == count
            value = pool
        elif op == 150:
            q = 0
            value = []
            while q < len(data):
                typ = data[q]
                q += 1
                if typ == 0:
                    end = data.index(0, q)
                    item = data[q:end].decode('utf-8')
                    q = end + 1
                elif typ == 1:
                    item, = struct.unpack_from('<f', data, q)
                    q += 4
                elif typ == 2:
                    item = None
                elif typ in (3, 4):
                    item = ('undefined',) if typ == 3 else ('register', data[q])
                    q += typ == 4
                elif typ == 5:
                    item = bool(data[q])
                    q += 1
                elif typ == 6:
                    item, = struct.unpack('<d', data[q + 4:q + 8] + data[q:q + 4])
                    q += 8
                elif typ == 7:
                    item, = struct.unpack_from('<i', data, q)
                    q += 4
                elif typ == 8:
                    item = pool[data[q]]
                    q += 1
                elif typ == 9:
                    index, = struct.unpack_from('<H', data, q)
                    q += 2
                    item = pool[index]
                else:
                    raise ValueError('unsupported Push type %d' % typ)
                if isinstance(item, float) and item.is_integer():
                    item = int(item)
                value.append(item)
            assert q == len(data)
        yield (off, op, value)
        if op in (155, 142):
            code_size, = struct.unpack_from('<H', data, len(data) - 2)
            p += code_size
            assert p <= len(block)

def assignments(actions, strict=False):
    """Evaluate pure literal member assignments; never execute arbitrary code."""
    i = 0
    while i < len(actions):
        off, op, vals = actions[i]
        if op == 136:
            i += 1
            continue
        start = i
        if op != 150 or vals not in (['_global'], ['_parent']):
            if strict:
                raise ValueError('unexpected initializer at %x' % off)
            i += 1
            continue
        stack = []
        try:
            while i < len(actions):
                _, op, vals = actions[i]
                i += 1
                if op == 150:
                    stack.extend(vals)
                elif op == 28:
                    root = stack.pop()
                    assert root in ('_global', '_parent')
                    stack.append(('path', root))
                elif op == 78:
                    key, obj = (stack.pop(), stack.pop())
                    assert isinstance(obj, tuple) and obj[0] == 'path'
                    stack.append(obj + (key,))
                elif op == 66:
                    count = stack.pop()
                    assert type(count) is int and 0 <= count <= len(stack)
                    stack.append([stack.pop() for _ in range(count)])
                elif op == 64:
                    ctor, count = (stack.pop(), stack.pop())
                    assert ctor == 'Array' and count == 0
                    stack.append([])
                elif op == 79:
                    value, key, path = (stack.pop(), stack.pop(), stack.pop())
                    assert not stack and isinstance(path, tuple) and (path[0] == 'path')
                    yield (off, path[1:], key, value)
                    break
                else:
                    raise ValueError('not a literal initializer')
            else:
                raise ValueError('unterminated initializer')
        except (AssertionError, IndexError, ValueError):
            if strict:
                raise
            i = start + 1

def parse(source):
    data = load_swf(source)
    blocks = list(action_blocks(data))
    assert [f for f, _, _ in blocks] == [1, 2, 3]
    titles, items = ({}, {})
    for off, path, key, val in assignments(list(read_actions(blocks[0][2]))):
        if path == ('_parent', 'subTitle'):
            assert isinstance(val, str) and key not in titles
            titles[key] = val
        elif path == ('_global', 'itemName'):
            assert isinstance(val, list) and len(val) == 2 and (key not in items)
            assert all((isinstance(s, str) for s in val))
            items[key] = val
    chapters = collections.defaultdict(dict)
    records = []
    for off, path, seq, arr in assignments(list(read_actions(blocks[1][2])), strict=True):
        assert len(path) == 3 and path[:2] == ('_global', 'msg')
        chapter = path[2]
        assert type(chapter) is int and type(seq) is int
        assert seq not in chapters[chapter]
        assert isinstance(arr, list) and len(arr) >= 10
        assert all((isinstance(s, str) for s in arr[8:10]))
        chapters[chapter][seq] = arr
        records.append({'chapter': chapter, 'seq': seq, 'offset': blocks[1][1] + off, 'data': arr})
    assert set(titles) == set(chapters)
    for chapter, recs in chapters.items():
        assert set(recs) == set(range(1, max(recs) + 1)), chapter
    return (records, titles, items)

def join_box(text):
    return text.replace('\r', '').replace('\n', '')

def render(records, titles, items):
    lines, mapping = ([], [])
    stat = collections.Counter()

    def emit(text, kind, source):
        text = join_box(text)
        if text:
            lines.append(text)
            mapping.append({'line': len(lines), 'kind': kind, **source})
            stat[kind] += 1
    last_chapter = None
    for record in records:
        chapter, seq, arr = (record['chapter'], record['seq'], record['data'])
        source = {k: record[k] for k in ('chapter', 'seq', 'offset')}
        if chapter != last_chapter:
            emit(titles[chapter], 'chapter_title', {'chapter': chapter})
            last_chapter = chapter
        typ = arr[0]
        if 2 <= typ <= 5:
            count = typ - 1
            assert len(arr) >= 11 + 2 * count
            assert all((isinstance(s, str) for s in arr[9:10 + count]))
            emit(arr[9], 'choice_prompt', source)
            for slot in range(10, 10 + count):
                emit(arr[slot], 'choice', {**source, 'slot': slot})
            stat['choice_blocks'] += 1
        else:
            assert typ in (0, 1, 6), typ
            name, text = (arr[8], join_box(arr[9]))
            if not text:
                stat['empty_message'] += 1
                continue
            if name:
                stat['named_message'] += 1
                first = text.lstrip()[:1]
                text = name + (text if first in ('「', '『', '（', '(') else '「' + text + '」')
            emit(text, 'message', source)
    for index, (title, desc) in sorted(items.items()):
        emit('【' + title + '】' + desc, 'item', {'item': index})
    assert len(lines) == stat['message'] + stat['choice_prompt'] + stat['choice'] + stat['chapter_title'] + stat['item']
    return (lines, mapping, dict(stat))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('game', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--summary', type=Path)
    args = ap.parse_args()
    source = args.game / 'sys' / 'scenario.swf'
    records, titles, items = parse(source)
    lines, mapping, stats = render(records, titles, items)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'source': str(source), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'chapters': len(titles), 'records': len(records), 'rows': len(lines), 'types': dict(collections.Counter((r['data'][0] for r in records))), **stats}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps({**summary, 'mapping': mapping}, ensure_ascii=False), encoding='utf-8')
if __name__ == '__main__':
    main()
