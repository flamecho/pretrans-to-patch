"""Guarded GSTL key/u64-ID/value tables with 64-bit string offsets.

Supported contract: little-endian 64-byte header, 24-byte rows, columns
[(string,0),(scalar,8),(string,16)], contiguous UTF-8/NUL pool and zero tail.
This is neither the 32-bit PSV variant nor a universal GSTL/GBNL codec.
The native reader must independently establish this contract for a new title.
"""
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(raw):
    require(len(raw) >= 64, 'Short GSTL header')
    h = struct.unpack_from('<16I', raw)
    require(raw[:4] == b'GSTL', 'Expected little-endian GSTL header')
    require(h[1:5] == (1, 16, 4, 1) and h[5] == 64,
            'Unsupported GSTL header/flags/row base')
    require(h[12] == 8 and not any(h[13:]), 'Expected 64-bit string offsets')
    base, count, stride, nfields, types, nstrings, pool = h[5:12]
    require(stride == 24 and nfields == 3, 'Unsupported row/column layout')
    require(base + count*stride == types and types + nfields*4 == pool <= len(raw),
            'Invalid row/type/pool bounds')
    columns = list(struct.iter_unpack('<HH', raw[types:pool]))
    require(columns == [(5, 0), (0, 8), (5, 16)], 'Unsupported column descriptors')
    require(nstrings <= len(raw)-pool, 'String count exceeds pool capacity')
    strings, cursor = {}, pool
    for _ in range(nstrings):
        end = raw.find(b'\0', cursor)
        require(end >= cursor, 'Unterminated UTF-8 string')
        strings[cursor-pool] = raw[cursor:end].decode('utf-8')
        cursor = end+1
    require(not any(raw[cursor:]), 'Unsupported nonzero pool trailer')
    rows = []
    for index in range(count):
        key, ident, value = struct.unpack_from('<3Q', raw, base+index*stride)
        require(key in strings and value in strings,
                f'Row {index} references a non-string boundary')
        rows.append(dict(index=index, id=ident, key=strings[key], value=strings[value],
                         key_offset=key, value_offset=value))
    require(len({r['key'] for r in rows}) == count, 'Duplicate symbolic keys')
    return dict(header=h, columns=columns, rows=rows, strings=strings, pool_end=cursor)


def rewrite(raw, values):
    """Append changed values; return (new_bytes, changed_symbolic_keys).

    Old pool strings remain intentionally. Their presence is not evidence that
    native row references still select them. Non-string cells and key references
    are frozen. Source data is parsed again and untouched intervals are checked.
    """
    source = read(raw)
    require(set(values) <= {r['key'] for r in source['rows']}, 'Unknown symbolic key')
    h = source['header']
    base, stride, pool = h[5], h[7], h[11]
    out, appended, changed = bytearray(raw[:source['pool_end']]), {}, []
    for row in source['rows']:
        text = values.get(row['key'], row['value'])
        require(isinstance(text, str) and '\0' not in text, 'Invalid replacement string')
        if text == row['value']:
            continue
        if text not in appended:
            appended[text] = len(out)-pool
            out.extend(text.encode('utf-8')+b'\0')
        struct.pack_into('<Q', out, base+row['index']*stride+16, appended[text])
        changed.append(row['key'])
    require(h[10]+len(appended) <= 0xffffffff, 'String-count overflow')
    struct.pack_into('<I', out, 40, h[10]+len(appended))
    out.extend(raw[source['pool_end']:])
    result = bytes(out)
    after = read(result)
    require(len(after['rows']) == len(source['rows']), 'Row count drift')
    masked = bytearray(result[:source['pool_end']])
    masked[40:44] = raw[40:44]
    for old, new in zip(source['rows'], after['rows']):
        require((old['index'], old['id'], old['key'], old['key_offset']) ==
                (new['index'], new['id'], new['key'], new['key_offset']),
                'Key/ID/non-string cell drift')
        require(new['value'] == values.get(old['key'], old['value']), 'Wrong active value')
        if old['key'] in changed:
            at = base+old['index']*stride+16
            masked[at:at+8] = raw[at:at+8]
        else:
            require(old == new, 'Untouched row drift')
    require(masked == raw[:source['pool_end']], 'Unapproved source-byte edit')
    require(result[after['pool_end']:] == raw[source['pool_end']:], 'Tail drift')
    return result, changed
