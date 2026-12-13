"""Independent retail-layout contracts missed by the v0.1.0 roundtrip checks."""
import struct

def layout_contracts(data, label=''):
    assert data[:4] == b'FLYT' and data[4:6] == b'\xff\xfe'
    assert struct.unpack_from('<I', data, 12)[0] == len(data)
    pos = struct.unpack_from('<H', data, 6)[0]
    count = struct.unpack_from('<H', data, 16)[0]
    issues, panes = ([], [])
    for _ in range(count):
        tag, length = struct.unpack_from('<4sI', data, pos)
        assert length >= 8 and pos + length <= len(data)
        block = data[pos:pos + length]
        if tag == b'txt1':
            assert length >= 164
            capacity, text_bytes = struct.unpack_from('<HH', block, 84)
            offset = struct.unpack_from('<I', block, 100)[0]
            name = block[12:36].split(b'\x00', 1)[0].decode('utf-8')
            measured = 0
            if offset:
                assert 164 <= offset < length
                end = offset
                while end + 2 <= length and block[end:end + 2] != b'\x00\x00':
                    end += 2
                assert end + 2 <= length, (label, name, 'unterminated UTF16')
                block[offset:end].decode('utf-16-le')
                measured = end + 2 - offset
            row = {'layout': label, 'pane': name, 'section_offset': pos, 'capacity_bytes': capacity, 'text_bytes': text_bytes, 'measured_text_bytes': measured}
            if capacity < text_bytes:
                issues.append({**row, 'reason': 'capacity_less_than_declared_text'})
            if text_bytes != measured:
                issues.append({**row, 'reason': 'declared_text_bytes_do_not_match_actual_utf16'})
            if offset and offset + capacity > length:
                issues.append({**row, 'reason': 'buffer_region_exceeds_section'})
            panes.append(row)
        pos += length
    assert pos == len(data)
    return {'issues': issues, 'panes': panes}

def sarc_contracts(data, label=''):
    assert data[:4] == b'SARC' and data[6:8] == b'\xff\xfe'
    assert struct.unpack_from('<I', data, 8)[0] == len(data)
    head = struct.unpack_from('<H', data, 4)[0]
    payload = struct.unpack_from('<I', data, 12)[0]
    assert data[head:head + 4] == b'SFAT'
    sfat_size, count, multiplier = struct.unpack_from('<HHI', data, head + 4)
    nodes = head + sfat_size
    names = nodes + count * 16
    assert data[names:names + 4] == b'SFNT'
    names += struct.unpack_from('<H', data, names + 4)[0]
    issues, textures, panes, extents, entries = ([], [], [], [], [])
    for i in range(count):
        expected_hash, attr, start, end = struct.unpack_from('<4I', data, nodes + i * 16)
        assert attr >> 24 == 1 and start <= end and (payload + end <= len(data))
        off = names + (attr & 16777215) * 4
        name = data[off:data.index(b'\x00', off)].decode('utf-8')
        h = 0
        for byte in name.encode('utf-8'):
            h = h * multiplier + byte & 4294967295
        assert h == expected_hash, (label, name, 'SFAT hash mismatch')
        begin = payload + start
        member = data[begin:payload + end]
        entries.append({'name': name, 'offset': begin, 'bytes': len(member)})
        extents.append((begin, payload + end))
        if member[:4] == b'BNTX':
            assert member[12:14] == b'\xff\xfe' and 4 <= member[14] <= 16
            alignment = 1 << member[14]
            assert struct.unpack_from('<I', member, 28)[0] == len(member)
            texture = {'archive': label, 'member': name, 'offset': begin, 'required_alignment': alignment, 'remainder': begin % alignment}
            textures.append(texture)
            if begin % alignment:
                issues.append({**texture, 'reason': 'BNTX_declared_alignment_violated'})
        elif member[:4] == b'FLYT':
            result = layout_contracts(member, label + '/' + name)
            issues.extend(result['issues'])
            panes.extend(result['panes'])
    extents.sort()
    assert all((left[1] <= right[0] for left, right in zip(extents, extents[1:])))
    return {'issues': issues, 'textures': textures, 'panes': panes, 'entries': entries}
