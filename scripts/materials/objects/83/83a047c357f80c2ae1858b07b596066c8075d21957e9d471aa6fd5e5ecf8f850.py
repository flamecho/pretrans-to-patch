"""Strict reader for the supplied 32-word System-NNN source variant."""
from pathlib import Path
import hashlib
import struct

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    path = Path(path)
    original = path.read_bytes()
    data = bytes((x ^ 255 for x in original))
    assert len(data) % 4 == 0 and len(data) >= 128
    h = struct.unpack_from('<12I', data)
    assert h[:3] == (32, 1717960705, 1431633921)
    assert data[48:58] == b'SPTHEADER0'
    tables = [('labels', h[8], h[9], 1145307139), ('messages', h[4], h[5], 1145307138), ('miscellaneous', h[6], h[7], 1145307137)]
    intervals = [(0, 128, 'header')]
    pools = {}
    for name, count, base, signature in tables:
        assert count >= 0 and 128 <= base * 4 - 16 <= base * 4 <= (base + count) * 4 <= len(data)
        header = struct.unpack_from('<4I', data, base * 4 - 16)
        assert header[1:] == (1717960705, 1431633922, signature)
        end = base * 4 - 16 + header[0] * 4
        assert (base + count) * 4 <= end <= len(data)
        if name == 'labels':
            assert header[0] == count + 4 and end == (base + count) * 4
        intervals.append((base * 4 - 16, base * 4, name + '_table_header'))
        if count:
            intervals.append((base * 4, (base + count) * 4, name + '_addresses'))
        addresses = list(struct.unpack_from('<' + str(count) + 'I', data, base * 4)) if count else []
        if name == 'labels':
            pools[name] = [4 * x for x in addresses]
            continue
        rows = []
        cursor = (base + count) * 4
        for index, address in enumerate(addresses):
            off = address * 4
            assert off == cursor
            stop = data.index(0, off, end)
            aligned_end = (stop + 4) // 4 * 4
            assert aligned_end <= end
            text = data[off:stop].decode('cp932', 'strict')
            rows.append(dict(index=index, offset=off, end=stop, slot_end=aligned_end, text=text, raw_sha256=sha(data[off:stop]), padding_sha256=sha(data[stop + 1:aligned_end])))
            intervals.append((off, aligned_end, name + '_string_slot'))
            cursor = aligned_end
        assert cursor == end
        pools[name] = rows
    code_end = h[9] * 4 - 16
    pos, commands = (128, [])
    while pos < code_end:
        n = struct.unpack_from('<I', data, pos)[0]
        assert n >= 3 and pos + n * 4 <= code_end
        words = struct.unpack_from('<' + str(n) + 'I', data, pos)
        commands.append(dict(offset=pos, words=words, raw_sha256=sha(data[pos:pos + n * 4])))
        pos += n * 4
    assert pos == code_end
    intervals.append((128, code_end, 'commands'))
    assert pools['labels'] == sorted(set(pools['labels']))
    assert pools['labels'][0] == 128
    offsets = {c['offset'] for c in commands}
    assert set(pools['labels']) <= offsets
    blocks = {}
    for i, begin in enumerate(pools['labels']):
        end = pools['labels'][i + 1] if i + 1 < len(pools['labels']) else code_end
        blocks[i] = [c for c in commands if begin <= c['offset'] < end]
    cursor, regions, auxiliary = (0, [], [])

    def auxiliary_to(end):
        nonlocal cursor
        while cursor < end:
            head = struct.unpack_from('<4I', data, cursor)
            assert head[0] >= 4 and cursor + head[0] * 4 <= end
            assert head[1:3] == (1717960705, 1431633922)
            assert head[3] in {1145307139, 1145307140, 1145307141, 1145307142, 1145307143, 1145307144}, (path.name, cursor, head)
            length = head[0] * 4
            auxiliary.append(dict(offset=cursor, header=head, values=list(struct.unpack_from('<' + str(head[0] - 4) + 'I', data, cursor + 16))))
            regions.append(dict(offset=cursor, length=length, role='auxiliary_u32_table_' + hex(head[3]), sha256=sha(data[cursor:cursor + length])))
            cursor += length
    for begin, end, role in sorted(intervals):
        assert cursor <= begin <= end <= len(data), (path.name, cursor, begin, role)
        auxiliary_to(begin)
        if begin != end:
            regions.append(dict(offset=begin, length=end - begin, role=role, sha256=sha(data[begin:end])))
        cursor = end
    auxiliary_to(len(data))
    assert cursor == len(data)
    return dict(path=path, original=original, data=data, header=h, commands=commands, blocks=blocks, regions=regions, auxiliary_tables=auxiliary, **pools)
