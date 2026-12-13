"""Update local Addressables bundle CRC/size while retaining catalog identities.

JSON catalogs use compact ObjectInitializationData extra records referenced by
byte offsets in seven-int location entries. Every offset must be relocated when
the serialized UTF-16 JSON record changes length.
"""
import base64
import json
from pathlib import Path
import struct
import zlib

def bundle_crc(data):
    from UnityPy.files.BundleFile import BundleFile
    from UnityPy.streams import EndianBinaryReader
    reader = EndianBinaryReader(data)
    assert reader.read_string_to_null() == 'UnityFS'
    obj = object.__new__(BundleFile)
    obj.signature = 'UnityFS'
    obj.version = reader.read_u_int()
    obj.version_player = reader.read_string_to_null()
    obj.version_engine = reader.read_string_to_null()
    obj.decryptor = None
    nodes, body = obj.read_fs(reader)
    return zlib.crc32(body.bytes) & 4294967295

def extra_records(blob):
    pos = 0
    records = []
    while pos < len(blob):
        start = pos
        kind = blob[pos]
        pos += 1
        assert kind == 7, ('unsupported Addressables serialized extra type', kind, start)
        n = blob[pos]
        pos += 1
        assembly = blob[pos:pos + n]
        pos += n
        n = blob[pos]
        pos += 1
        class_name = blob[pos:pos + n]
        pos += n
        header = blob[start:pos]
        n = struct.unpack_from('<I', blob, pos)[0]
        pos += 4
        text = blob[pos:pos + n].decode('utf-16-le')
        pos += n
        value = json.loads(text)
        records.append({'offset': start, 'header': header, 'class': class_name.decode(), 'value': value, 'raw': blob[start:pos]})
    assert pos == len(blob)
    return records

def patch_catalog(source, payload, original_bundles):
    """payload maps unchanged relative file names to replacement bundle bytes."""
    catalog = json.loads(source.decode('utf-8-sig'))
    records = extra_records(base64.b64decode(catalog['m_ExtraDataString']))
    entries = bytearray(base64.b64decode(catalog['m_EntryDataString']))
    count = struct.unpack_from('<I', entries)[0]
    assert len(entries) == 4 + 28 * count
    options = {record['value']['m_Hash']: record for record in records}
    proof = []
    changed_offsets = set()
    for name, data in payload.items():
        if not name.endswith('.bundle'):
            continue
        old = original_bundles[name]
        key = Path(name).stem.rsplit('_', 1)[-1]
        record = options[key]
        value = record['value']
        assert value['m_BundleSize'] == len(old), (name, value['m_BundleSize'], len(old))
        old_crc = bundle_crc(old)
        assert value['m_Crc'] == old_crc, (name, value['m_Crc'], old_crc)
        assert not value['m_UseUWRForLocalBundles'], 'This updater only handles verified local bundles'
        new_crc = bundle_crc(data)
        assert new_crc != old_crc and data != old
        proof.append({'path': name, 'source_crc32': old_crc, 'output_crc32': new_crc, 'source_size': len(old), 'output_size': len(data), 'hash_identity_retained': key})
        value['m_Crc'] = new_crc
        value['m_BundleSize'] = len(data)
        changed_offsets.add(record['offset'])
    assert len(changed_offsets) == sum((n.endswith('.bundle') for n in payload))
    result = bytearray()
    relocations = {}
    for record in records:
        relocations[record['offset']] = len(result)
        if record['offset'] not in changed_offsets:
            result.extend(record['raw'])
            continue
        text = json.dumps(record['value'], ensure_ascii=False, separators=(',', ':')).encode('utf-16-le')
        result.extend(record['header'])
        result.extend(struct.pack('<I', len(text)))
        result.extend(text)
    for i in range(count):
        pos = 4 + 28 * i + 16
        off = struct.unpack_from('<i', entries, pos)[0]
        if off < 0:
            continue
        assert off in relocations, (i, off)
        struct.pack_into('<i', entries, pos, relocations[off])
    catalog['m_ExtraDataString'] = base64.b64encode(result).decode('ascii')
    catalog['m_EntryDataString'] = base64.b64encode(entries).decode('ascii')
    encoded = json.dumps(catalog, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    check = json.loads(encoded)
    new_records = {r['offset']: r for r in extra_records(base64.b64decode(check['m_ExtraDataString']))}
    found = set()
    for i in range(count):
        row = struct.unpack_from('<7i', base64.b64decode(check['m_EntryDataString']), 4 + 28 * i)
        if row[4] < 0:
            continue
        option = new_records[row[4]]['value']
        internal = check['m_InternalIds'][row[0]]
        for p in proof:
            if Path(p['path']).name not in internal:
                continue
            assert option['m_Crc'] == p['output_crc32'] and option['m_BundleSize'] == p['output_size']
            found.add(p['path'])
    assert found == {p['path'] for p in proof}
    return (encoded, proof)
