"""Strict title-specific QPI/QPK codec, preserving non-target stored blocks."""
from pathlib import Path
import hashlib
import struct
import zlib

def sha(data):
    return hashlib.sha256(data).hexdigest()

def parse(index, data):
    if not (index[:4] == b'QPI\x00' and data[:4] == b'QPK\x00'):
        raise ValueError('Unsupported or malformed source structure')
    count = struct.unpack_from('<I', index, 4)[0]
    if not len(index) == 20 + (count + 1) * 8:
        raise ValueError('Unsupported or malformed source structure')
    if not index[4:20] == data[4:20]:
        raise ValueError('Unsupported or malformed source structure')
    entries = []
    last_end = 20
    for number in range(count + 1):
        offset, flags = struct.unpack_from('<II', index, 20 + number * 8)
        live = bool(flags and (not flags & 2147483648))
        item = {'index': number, 'offset': offset, 'flags': flags, 'live': live}
        if live:
            size = flags & 1073741823
            if not (offset >= last_end and offset % 2048 == 0):
                raise ValueError('Unsupported or malformed source structure')
            if not not any(data[last_end:offset]):
                raise ValueError((number, 'unexpected gap data'))
            if flags & 1073741824:
                if not data[offset:offset + 4] == b'CZL\x00':
                    raise ValueError('Unsupported or malformed source structure')
                packed, original = struct.unpack_from('<II', data, offset + 4)
                if not original == size:
                    raise ValueError('Unsupported or malformed source structure')
                end = offset + 12 + packed
                compressed = data[offset + 12:end]
                dec = zlib.decompressobj()
                raw = dec.decompress(compressed) + dec.flush()
                if not (dec.eof and (not dec.unused_data) and (not dec.unconsumed_tail)):
                    raise ValueError('Unsupported or malformed source structure')
            else:
                end = offset + size
                raw = data[offset:end]
            if not (len(raw) == size and end <= len(data)):
                raise ValueError('Unsupported or malformed source structure')
            item.update(raw=raw, stored=data[offset:end])
            last_end = end
        elif not offset == last_end:
            raise ValueError((number, offset, last_end))
        entries.append(item)
    if not last_end == len(data):
        raise ValueError(('unparsed tail', last_end, len(data)))
    return entries

def build(index, data, replacements):
    entries = parse(index, data)
    if not set(replacements) <= {x['index'] for x in entries if x['live']}:
        raise ValueError('Unsupported or malformed source structure')
    new_index = bytearray(index[:20])
    new_data = bytearray(data[:20])
    report = []
    for item in entries:
        number, flags = (item['index'], item['flags'])
        if not item['live']:
            new_index.extend(struct.pack('<II', len(new_data), flags))
            continue
        raw = replacements.get(number, item['raw'])
        changed = raw != item['raw']
        if changed:
            if not len(raw) < 1073741824:
                raise ValueError('Unsupported or malformed source structure')
            if flags & 1073741824:
                compressed = zlib.compress(raw, 9)
                stored = b'CZL\x00' + struct.pack('<II', len(compressed), len(raw)) + compressed
            else:
                stored = raw
            flags = flags & 3221225472 | len(raw)
        else:
            stored = item['stored']
        new_data.extend(b'\x00' * (-len(new_data) % 2048))
        offset = len(new_data)
        new_index.extend(struct.pack('<II', offset, flags))
        new_data.extend(stored)
        report.append({'index': number, 'changed': changed, 'source_sha256': sha(item['raw']), 'target_sha256': sha(raw), 'stored_unchanged': not changed, 'source_size': len(item['raw']), 'target_size': len(raw)})
    rebuilt = parse(bytes(new_index), bytes(new_data))
    for old, new in zip(entries, rebuilt):
        if not old['live'] == new['live']:
            raise ValueError('Unsupported or malformed source structure')
        if old['live']:
            if not new['raw'] == replacements.get(old['index'], old['raw']):
                raise ValueError('Unsupported or malformed source structure')
            if old['index'] not in replacements:
                if not new['stored'] == old['stored']:
                    raise ValueError('Unsupported or malformed source structure')
    return (bytes(new_index), bytes(new_data), report)
