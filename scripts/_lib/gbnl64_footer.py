"""Guarded footer GBNL variant: LE rows, u64 pool-relative UTF-8 references.

Requires independently established table/consumer semantics. Supports only
column kinds 0/u32, 1/u8, 2/u16 and 5/string, and the documented 64-byte footer.
Does not decide which string columns are display values versus lookup keys.
"""
import struct


def read(blob):
    if len(blob) < 64:
        raise ValueError('GBNL footer missing')
    footer = len(blob) - 64
    header = struct.unpack_from('<16I', blob, footer)
    if (blob[footer:footer + 4] != b'GBNL' or header[1:4] != (1, 16, 4)
            or header[4] not in (0, 1) or header[5] != 0
            or header[12:] != (8, 0, 0, 0)):
        raise ValueError('unsupported GBNL footer variant')
    count, stride, nfields, types, nstrings, pool = header[6:12]
    if not (stride and count * stride <= types <= footer
            and types + nfields * 4 <= (pool or footer)):
        raise ValueError('invalid row/descriptor/pool extents')
    columns = list(struct.iter_unpack('<HH', blob[types:types + nfields * 4]))
    sizes = {0: 4, 1: 1, 2: 2, 5: 8}
    used = set()
    for kind, offset in columns:
        if kind not in sizes or offset + sizes[kind] > stride:
            raise ValueError('unsupported or out-of-row column')
        cells = set(range(offset, offset + sizes[kind]))
        if used & cells:
            raise ValueError('overlapping column descriptors')
        used.update(cells)
    if bool(nstrings) != bool(pool) or (nstrings and not pool < footer):
        raise ValueError('invalid string-pool presence')
    strings = {}
    cursor = pool
    for _ in range(nstrings):
        end = blob.find(b'\0', cursor, footer)
        if end < 0:
            raise ValueError('unterminated string')
        strings[cursor - pool] = blob[cursor:end].decode('utf-8')
        cursor = end + 1
    if nstrings and any(blob[cursor:footer]):
        raise ValueError('unexpected bytes after string pool')
    values = []
    for row in range(count):
        for kind, offset in columns:
            if kind == 5:
                reference, = struct.unpack_from('<Q', blob, row * stride + offset)
                if reference not in strings:
                    raise ValueError('string reference is not a pool entry start')
                values.append({'row': row, 'column': offset, 'offset': reference,
                               'text': strings[reference]})
    return {'footer': footer, 'header': header, 'columns': columns,
            'strings': strings, 'pool_end': cursor, 'values': values}


def rewrite(blob, edits):
    """Append values and change selected row/column references only.

    An empty/no-change edit map returns identical original bytes, including
    numeric-only tables. Old pool entries remain and are not active coverage.
    """
    source = read(blob)
    allowed = {(v['row'], v['column']) for v in source['values']}
    if not set(edits) <= allowed:
        raise ValueError('unknown row/string-column selector')
    changed = [v for v in source['values']
               if edits.get((v['row'], v['column']), v['text']) != v['text']]
    if not changed:
        return bytes(blob)
    out = bytearray(blob[:source['pool_end']])
    added = {}
    for value in changed:
        text = edits[value['row'], value['column']]
        if not isinstance(text, str) or '\0' in text:
            raise ValueError('expected NUL-free text')
        if text not in added:
            added[text] = len(out) - source['header'][11]
            out.extend(text.encode('utf-8') + b'\0')
        struct.pack_into('<Q', out, value['row'] * source['header'][7]
                         + value['column'], added[text])
    out.extend(b'\0' * (-len(out) % 16))
    header = list(source['header'])
    header[10] += len(added)
    out.extend(struct.pack('<16I', *header))
    check = read(out)
    for before, after in zip(source['values'], check['values']):
        if after['text'] != edits.get((before['row'], before['column']), before['text']):
            raise ValueError('active-pointer readback mismatch')
    return bytes(out)
