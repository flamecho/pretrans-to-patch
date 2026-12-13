raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, re, struct, collections
ROOT = Path(__file__).parent
OUT = ROOT / 'members'
OUT.mkdir(exist_ok=True)

def read_map(data):
    offset = data.find(b'pamm')
    if offset < 0:
        raise ValueError('No little-endian mmap')
    start = offset + 8
    head, entry, count = struct.unpack_from('<HHI', data, start)
    chunks = {}
    for i in range(count):
        position = start + head + i * entry
        tag = data[position:position + 4][::-1].decode('latin1')
        size, off = struct.unpack_from('<II', data, position + 4)
        if off + 8 + size <= len(data) and size:
            chunks[i] = (tag, off, size)
    return chunks
all_files = {}
for path in sorted((ROOT / 'input').iterdir()):
    data = path.read_bytes()
    chunks = read_map(data)
    meta = ROOT / 'decompiled' / path.stem / 'chunks'
    key_path = next(meta.glob('KEY_*.json'))
    key_text = key_path.read_text(encoding='ascii')
    keys = [{'sectionID': int(a), 'castID': int(b), 'fourCC': c} for a, b, c in re.findall('"sectionID": (\\d+),\\s*"castID": (\\d+),\\s*"fourCC": "([^"\\r\\n]*)"', key_text)]
    cast_info = {}
    for entry in keys:
        if entry['fourCC'] != 'STXT':
            continue
        child, parent = (entry['sectionID'], entry['castID'])
        if child not in chunks or parent not in chunks:
            raise ValueError((path.name, child, parent))
        tag, off, size = chunks[parent]
        assert tag == 'CASt'
        body = data[off + 8:off + 8 + size]
        kind = struct.unpack_from('>I', body)[0]
        if kind != 3:
            continue
        description = (meta / ('CASt-%d.json' % parent)).read_text(encoding='ascii')
        name_match = re.search('"name": "(.*)"', description)
        name_raw = name_match[1] if name_match else ''
        name = name_raw if '\\' not in name_raw else None
        tag, off, size = chunks[child]
        assert tag == 'STXT'
        body = data[off + 8:off + 8 + size]
        head, count, attr = struct.unpack_from('>III', body)
        assert head == 12 and count <= len(body) - 12
        text = body[12:12 + count].decode('cp932', 'strict')
        record = {'name': name, 'name_raw': name_raw, 'cast': parent, 'chunk': child, 'offset': off, 'text': text}
        cast_info[str(parent)] = record
    all_files[path.stem] = list(cast_info.values())
    (OUT / (path.stem + '.json')).write_text(json.dumps(list(cast_info.values()), ensure_ascii=False, indent=2), encoding='utf-8')
    print(path.name, 'linked text members', len(cast_info), 'unknown names', sum((x['name'] is None for x in cast_info.values())))
    if path.stem == 'kyotu':
        for record in cast_info.values():
            if record['name'] in ('namaeText', 'yobinaData', 'basyoData'):
                print(record['name'], repr(record['text'][:650]))
    if path.stem in ('prologue', 'ending', 'main'):
        print(' NAMES', [x['name'] or x['name_raw'] for x in list(cast_info.values())[:25]])
(ROOT / 'all_members.json').write_text(json.dumps(all_files, ensure_ascii=False), encoding='utf-8')
exe = ROOT / 'src/[PC-JP]王宮夜想曲/program files/月下氷人/王宮夜想曲/start.exe'
data = exe.read_bytes()
for magic in (b'XFIR', b'RIFX'):
    pos = data.find(magic)
    while pos >= 0:
        size = struct.unpack_from('<I' if magic == b'XFIR' else '>I', data, pos + 4)[0] + 8
        if size > 100 and pos + size <= len(data):
            print('EXE MOVIE', pos, size, data[pos:pos + 12])
            (ROOT / 'input' / ('projector_%d.dir' % pos)).write_bytes(data[pos:pos + size])
        pos = data.find(magic, pos + 1)
