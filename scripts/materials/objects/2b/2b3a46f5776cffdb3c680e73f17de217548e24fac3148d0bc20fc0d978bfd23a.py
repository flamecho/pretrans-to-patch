# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read the verified TENOKE installer without executing its program."""
import base64, hashlib, json, re, struct
from pathlib import Path
SETUP_HASH = '449922b94da9f0c67f5d08eb45caf64225338e8904a7a6a83dde3e1bc4cc736d'

def snappy(data):
    pos = 0
    size = 0
    shift = 0
    while True:
        c = data[pos]
        pos += 1
        size |= (c & 127) << shift
        shift += 7
        if not c & 128:
            break
        if shift > 35:
            raise ValueError('Invalid Snappy size')
    if size > 10000000:
        raise ValueError('Unexpected compressed metadata size')
    out = bytearray()
    while len(out) < size:
        tag = data[pos]
        pos += 1
        kind = tag & 3
        if kind == 0:
            n = tag >> 2
            if n >= 60:
                w = n - 59
                n = int.from_bytes(data[pos:pos + w], 'little')
                pos += w
            n += 1
            if pos + n > len(data):
                raise ValueError('Truncated Snappy literal')
            out.extend(data[pos:pos + n])
            pos += n
        else:
            if kind == 1:
                n = 4 + (tag >> 2 & 7)
                back = (tag & 224) << 3 | data[pos]
                pos += 1
            else:
                width = 2 if kind == 2 else 4
                n = 1 + (tag >> 2)
                back = int.from_bytes(data[pos:pos + width], 'little')
                pos += width
            if not 0 < back <= len(out):
                raise ValueError('Invalid Snappy copy')
            for _ in range(n):
                out.append(out[-back])
        if len(out) > size:
            raise ValueError('Snappy output overflow')
    if pos != len(data):
        raise ValueError('Unconsumed Snappy bytes')
    return bytes(out)

def index(installer):
    import pefile
    exe = (installer / 'SETUP.exe').read_bytes()
    if hashlib.sha256(exe).hexdigest() != SETUP_HASH:
        raise ValueError('Installer build changed')
    pe = pefile.PE(data=exe, fast_load=True)
    key = pe.get_data(5974560 - pe.OPTIONAL_HEADER.ImageBase, 24)
    source = installer / 'SETUP.bin'
    total = source.stat().st_size

    def header(f):
        start = f.tell()
        raw = f.read(4)
        if len(raw) != 4:
            raise ValueError('Truncated entry header')
        a, b, c, d = raw
        n = int.from_bytes(bytes([a ^ 255, b ^ a, c ^ b, d ^ c]), 'little') - 202212
        if not 68 <= n <= 4096:
            raise ValueError('Entry header length')
        enc = f.read(n)
        if len(enc) != n:
            raise ValueError('Truncated entry header body')
        h = bytes((c ^ key[i % 24] for i, c in enumerate(enc)))
        parts = h[68:].decode('utf-16le').split('\x00')
        if len(parts) < 3 or parts[2:].count('') != len(parts[2:]):
            raise ValueError('Invalid entry strings')
        return {'start': start, 'header': n, 'packed': struct.unpack_from('<Q', h)[0], 'size': struct.unpack_from('<Q', h, 8)[0], 'mode': struct.unpack_from('<I', h, 16)[0], 'xor': struct.unpack_from('<I', h, 20)[0], 'next': struct.unpack_from('<Q', h, 36)[0], 'payload': f.tell(), 'name': parts[0], 'path': parts[1]}
    with source.open('rb') as f:
        info = header(f)
        payload = bytearray(f.read(info['packed']))
        struct.pack_into('<I', payload, 0, struct.unpack_from('<I', payload)[0] ^ info['xor'])
        decoded = snappy(payload)
        if len(decoded) != info['size']:
            raise ValueError('Installer info length mismatch')
        declared = struct.unpack_from('<Q', decoded)[0]
        rows = []
        while f.tell() < total:
            row = header(f)
            if row['payload'] + row['packed'] > total:
                raise ValueError('Entry outside installer')
            rows.append(row)
            f.seek(row['payload'] + row['packed'])
        if f.tell() != total or len(rows) != declared + 1:
            raise ValueError('Installer coverage mismatch')
    return rows

def dependencies(catalog):
    cat = json.loads(catalog.read_text(encoding='utf-8'))
    ids = cat['m_InternalIds']
    raw = base64.b64decode(cat['m_EntryDataString'])
    count = struct.unpack_from('<I', raw)[0]
    if len(raw) != 4 + 28 * count:
        raise ValueError('Catalog entry size')
    entries = [struct.unpack_from('<7i', raw, 4 + 28 * i) for i in range(count)]
    raw = base64.b64decode(cat['m_BucketDataString'])
    off = 4
    buckets = []
    for _ in range(struct.unpack_from('<I', raw)[0]):
        _, n = struct.unpack_from('<2I', raw, off)
        off += 8
        buckets.append(struct.unpack_from('<' + 'I' * n, raw, off))
        off += 4 * n
    if off != len(raw):
        raise ValueError('Catalog bucket consumption')
    paths = {p for p in ids if '/Scripts/' in p or '/Static/' in p or '/Configuration/' in p or p.endswith('.unity')}
    seen = set()
    bundles = set()
    lookup = []

    def visit(i):
        if i in seen:
            return
        seen.add(i)
        row = entries[i]
        p = ids[row[0]]
        if p.endswith('.bundle'):
            bundles.add(p.replace('\\', '/').rsplit('/', 1)[-1])
        if row[2] >= 0:
            for child in buckets[row[2]]:
                visit(child)
    for i, row in enumerate(entries):
        if ids[row[0]] in paths:
            visit(i)
    return (paths, bundles)

def export(installer, output):
    rows = index(installer)
    output = output.resolve()
    exported = {}

    def take(row, f):
        rel = (row['path'] + row['name']).replace('\\', '/')
        dest = (output / rel).resolve()
        if not dest.is_relative_to(output) or Path(rel).is_absolute():
            raise ValueError('Unsafe installer path')
        if row['mode'] != 0 or row['packed'] != row['size']:
            raise ValueError('Selected resource is compressed')
        f.seek(row['payload'])
        payload = f.read(row['packed'])
        if len(payload) != row['size']:
            raise ValueError('Selected resource length')
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(payload)
        exported[rel] = {'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
    with (installer / 'SETUP.bin').open('rb') as f:
        for row in rows:
            rel = (row['path'] + row['name']).replace('\\', '/')
            wanted = rel == 'astoriafateskiss/GameAssembly.dll' or rel.endswith('/global-metadata.dat')
            wanted |= bool(re.fullmatch('astoriafateskiss/astoriafateskiss_Data/(?:[^/]+\\.assets|globalgamemanagers|level\\d+|app\\.info|boot\\.config)', rel))
            wanted |= rel.endswith('/aa/catalog.json')
            if wanted:
                take(row, f)
        data = output / 'astoriafateskiss/astoriafateskiss_Data'
        paths, bundles = dependencies(data / 'StreamingAssets/aa/catalog.json')
        selected = [row for row in rows if row['name'] in bundles]
        if len(selected) != len(bundles):
            raise ValueError('Catalog bundle not in installer')
        for row in selected:
            take(row, f)
    manifest = {'installer_entries': len(rows), 'bundles': len(bundles), 'scripts': sum((p.endswith('.nani') for p in paths)), 'exported': exported}
    (output / 'astoria_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    return manifest
