import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import ast, json, re, struct
ROOT = Path(_ptp_config.value('input_05e4b44c95'))

def cjson(path):
    s = path.read_bytes().decode('latin1')
    s = re.sub('"(?:\\\\.|[^"\\\\])*"', lambda m: json.dumps(ast.literal_eval(m[0]), ensure_ascii=True), s)
    return json.loads(s)

def jp(s):
    return s.encode('latin1').decode('cp932')

def chunks(data):
    p = data.index(b'pamm') + 8
    h, w, n = struct.unpack_from('<HHI', data, p)
    result = {}
    for i in range(n):
        q = p + h + i * w
        tag = data[q:q + 4][::-1].decode('latin1')
        size, off = struct.unpack_from('<II', data, q + 4)
        if size and off + 8 + size <= len(data):
            result[i] = (tag, off, size)
    return result

def member_metadata(stem):
    folder = ROOT / 'decompiled' / stem / 'chunks'
    records = {}
    for p in folder.glob('CASt-*.json'):
        m = cjson(p)
        m['name'] = jp(m.get('info', {}).get('name', ''))
        records[int(p.stem.split('-')[1])] = m
    return records

def cast_map(stem):
    folder = ROOT / 'decompiled' / stem / 'chunks'
    keys = cjson(next(folder.glob('KEY_*')))['entries']
    mc = next(folder.glob('MCsL*'), None)
    ids = {e['id']: i for i, e in enumerate(cjson(mc)['entries'], 1) if e['id'] != 1024} if mc else {1024: 1}
    result = {}
    for k in keys:
        if k['fourCC'] == 'CAS*':
            lib = ids.get(k['castID'], 1)
            p = folder / ('CAS_-%d.json' % k['sectionID'])
            if p.exists():
                for i, chunk in enumerate(cjson(p)['memberIDs'], 1):
                    if chunk:
                        result[lib, i] = chunk
    return result

def score(stem):
    p = next((p for p in (ROOT / 'input').iterdir() if p.stem == stem))
    data = p.read_bytes()
    cmap = chunks(data)
    tag, off, size = next((v for v in cmap.values() if v[0] == 'VWSC'))
    b = data[off + 8:off + 8 + size]
    length, ver, start = struct.unpack_from('>IiI', b)
    n, list_size, maxlen = struct.unpack_from('>III', b, start)
    base = start + 12 + list_size * 4
    offsets = struct.unpack_from('>%dI' % list_size, b, start + 12)
    head = base + offsets[0]
    size, frameoff, nframes, version, record, channels, displayed = struct.unpack_from('>IIIHHHH', b, head)
    assert record == 48, (stem, record)
    state = bytearray(288 + record * displayed)
    pos = head + 20
    frames = []
    while pos < base + size:
        width = struct.unpack_from('>H', b, pos)[0]
        if not width:
            break
        end = pos + width
        pos += 2
        while pos < end:
            count, where = struct.unpack_from('>HH', b, pos)
            pos += 4
            state[where:where + count] = b[pos:pos + count]
            pos += count
        assert pos == end
        sprites = []
        for ch in range(displayed):
            q = 288 + ch * record
            kind = state[q]
            if not kind:
                continue
            lib, member, detail, y, x, h, w = struct.unpack_from('>HHIhhhh', state, q + 4)
            if h <= 0 or w <= 0:
                continue
            sprites.append({'ch': ch + 1, 'type': kind, 'lib': lib, 'member': member, 'detail': detail, 'x': x, 'y': y, 'h': h, 'w': w, 'blend': state[q + 21]})
        frames.append({'n': len(frames) + 1, 'sprites': sprites})
    return {'version': version, 'record': record, 'nframes': nframes, 'frames': frames, 'detail_offsets': [base + o for o in offsets], 'data': b}

def bindings(stem, s=None):
    s = s or score(stem)
    folder = ROOT / 'decompiled' / stem / 'chunks'
    libs = {i: jp(e['name']) for i, e in enumerate(cjson(next(folder.glob('MCsL*')))['entries'], 1)}
    libs = {i: stem if name in ('内蔵', 'evDB') or not (ROOT / 'lingo' / name).exists() else name for i, name in libs.items()}
    result = []
    seen = set()
    offsets = s['detail_offsets']
    b = s['data']
    for frame in s['frames']:
        for sp in frame['sprites']:
            index = sp['detail']
            if not index or index + 2 >= len(offsets):
                continue
            details = b[offsets[index + 1]:offsets[index + 2]]
            if len(details) % 8:
                raise ValueError((stem, index, len(details)))
            for pos in range(0, len(details), 8):
                lib, member, init = struct.unpack_from('>HHI', details, pos)
                param = b[offsets[init]:offsets[init + 1]].split(b'\x00', 1)[0].decode('cp932') if init else ''
                script = '%s/BehaviorScript_%d.ls' % (libs[lib], member)
                key = (script, param)
                if key not in seen:
                    seen.add(key)
                    result.append({'script': script, 'param': param, 'frame': frame['n'], 'channel': sp['ch']})
    return result
