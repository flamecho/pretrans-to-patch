"""Read CP932 text from linked Director XFIR MV93 cast members in CAS* order."""
import re
import struct


def cast_text(data):
    if data[:4] != b'XFIR' or data[8:12] != b'39VM':
        raise ValueError('Expected XFIR MV93')
    table = struct.unpack_from('<I', data, 24)[0]
    header, stride, capacity, used = struct.unpack_from('<HHII', data, table + 8)
    if data[table:table+4] != b'pamm' or used > capacity or stride < 12:
        raise ValueError('Invalid mmap')
    chunks = {}
    for index in range(used):
        tag, size, offset = struct.unpack_from('<4sII', data, table + 8 + header + index * stride)
        if tag not in {b'*YEK', b'*SAC', b'tSAC', b'DEMX'}:
            continue
        if struct.unpack_from('<4sI', data, offset) != (tag, size) or offset+8+size > len(data):
            raise ValueError(('Invalid chunk', index))
        chunks[index] = (tag[::-1], data[offset+8:offset+8+size], offset+8)
    keys, = [body for tag, body, offset in chunks.values() if tag == b'KEY*']
    order, = [body for tag, body, offset in chunks.values() if tag == b'CAS*']
    links = {}
    for index in range(struct.unpack_from('<I', keys, 8)[0]):
        child, parent, tag = struct.unpack_from('<II4s', keys, 12 + index * 12)
        if tag == b'DEMX' and parent != 1024:
            if parent in links or chunks[child][0] != b'XMED':
                raise ValueError(('Invalid link', parent, child))
            links[parent] = child
    for slot, (parent,) in enumerate(struct.iter_unpack('>I', order), 1):
        if parent not in links:
            continue
        child = links.pop(parent)
        member = chunks[parent][1]
        name_pos = 34 + 4 * (1 + struct.unpack_from('>H', member, 32)[0])
        name = member[name_pos+1:name_pos+1+member[name_pos]].decode('cp932')
        _, body, base = chunks[child]
        payload = bytearray()
        runs = []
        for match in re.finditer(rb'\x030002([0-9A-F]{8})([0-9A-F]{8})\x00([0-9A-F]+),', body):
            size, logical, length = (int(value, 16) for value in match.groups())
            start = match.end()
            end = start + length
            if logical != len(payload) or end+1 != match.start()+21+size or body[end:end+1] != b'\x03':
                raise ValueError(('Invalid text run', child, start))
            payload.extend(body[start:end])
            runs.append((base+start, length))
        if not runs and b'\x030002' in body:
            raise ValueError(('Unsupported text run', child))
        yield slot, name, child, runs, payload.decode('cp932')
    if links:
        raise ValueError(('Unlisted cast members', list(links)))
