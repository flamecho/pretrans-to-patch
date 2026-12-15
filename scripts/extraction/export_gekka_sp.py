"""Export the verified 月下の契り 特別編 single-track IMG into four new files."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

from _lib.safeio import preflight_targets, write_new
from export_gekka import project_message
from iso9660 import parse_record

IMAGE = '4305cf234a66f4895257c40ee121d1aefc4c9358cb4066906fe0be7b19475a84'
TEXT = '65fdc917f4246e39278fd5be4c99d41a0a0ea3e34e0afb23c3086176cbf0925b'
SCRIPTS = {
    'SCRIPT/Code.ssb': 'bfcfc17d127a24734175e526fc743d4eaa1918ab004ffa59b1de57ac83eb80dc',
    'SCRIPT/Data.ssb': '7da4b611f101507abc1a7b2c3b473a276994e1b8b2a951ba91072aac7c1a5d3f',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def extent(stream, offset, size):
    if offset % 2048 or not 0 <= offset <= offset + size <= 53692 * 2048:
        raise ValueError('Invalid PVD extent')
    stream.seek(offset // 2048 * 2352)
    data = bytearray()
    while len(data) < size:
        sector = stream.read(2352)
        if len(sector) != 2352 or sector[:12] != b'\0' + b'\xff'*10 + b'\0' or sector[15] != 1:
            raise ValueError('Expected MODE1/2352')
        data.extend(sector[16:2064])
    return bytes(data[:size])


def read_image(stream):
    checksum = hashlib.sha256()
    for block in iter(lambda: stream.read(1048576), b''):
        checksum.update(block)
    if checksum.hexdigest() != IMAGE:
        raise ValueError('Unsupported IMG digest')
    pvd = extent(stream, 16*2048, 2048)
    root = parse_record(pvd[156:156+pvd[156]])
    pending = [('', root)]
    members, scripts, seen = [], {}, set()
    while pending:
        prefix, directory = pending.pop()
        data = extent(stream, directory['offset'], directory['bytes'])
        pos = 0
        while pos < len(data):
            length = data[pos]
            if not length:
                pos = (pos//2048+1)*2048
                continue
            entry = parse_record(data[pos:pos+length])
            pos += length
            name = entry.pop('name')
            if name in (b'\0', b'\1'):
                continue
            path = prefix + name.decode('cp932')
            key = (path, entry['flags'] & 4)
            if key in seen:
                raise ValueError('Duplicate member with same association')
            seen.add(key)
            if entry['flags'] & 2:
                pending.append((path+'/', entry))
                continue
            payload = extent(stream, entry['offset'], entry['bytes'])
            members.append(dict(path=path, **entry, sha256=digest(payload)))
            if path in SCRIPTS and not entry['flags'] & 4:
                scripts[path] = payload
    if len(members) != 197 or {path: digest(raw) for path, raw in scripts.items()} != SCRIPTS:
        raise ValueError('Unexpected volume or script pair')
    return members, scripts


def extract(scripts):
    words = struct.unpack('<80624I', scripts['SCRIPT/Code.ssb'])
    plain = scripts['SCRIPT/Data.ssb'].translate(bytes(value ^ 170 for value in range(256)))
    pool = {}
    for match in re.finditer(rb'[^\0]+', plain):
        if match.start() % 4:
            raise ValueError('Unaligned pool entry')
        pool[match.start()//4] = dict(offset=match.start(), raw_hex=match.group().hex(),
                                      text=match.group().decode('cp932'))
    rows, menus, used = [], [], set()
    for pos, opcode in enumerate(words[:-1]):
        if words[pos+1] != 0x8000000C:
            continue
        if opcode == 0xABEB:
            menus.append(dict(code_word=pos, params=words[pos-8:pos],
                              label=pool.get(words[pos-2], {}).get('text')))
        if opcode != 0xA9F7:
            continue
        params = words[pos-7:pos]
        name, zero, flag, first, second, style, mid = params
        speaker = pool[name]['text'] if name else ''
        body = pool[first]['text']
        if (zero or style != 17 or flag != 1+bool(name)+body.count('\r') or
                pool[first]['raw_hex'] != pool[second]['raw_hex']):
            raise ValueError(f'Unexpected message at word {pos}')
        used.update((name, first, second, mid))
        rows.append(dict(line=len(rows)+1, code_word=pos, scene='LOPENING', params=params,
                         message_id=pool[mid]['text'], speaker=pool[name] if name else None,
                         body=pool[first], body_copy=pool[second], text=project_message(speaker, body)))
    other = [dict(key=key, text=item['text']) for key,item in pool.items()
             if key not in used and not item['text'].isascii()]
    text = ''.join(row['text']+'\n' for row in rows).encode('utf-8-sig')
    if (len(pool), len(rows), len(menus), len(other), digest(text)) != (2684, 320, 15, 307, TEXT):
        raise ValueError('Reading or coverage mismatch')
    mapping = ''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows).encode()
    return text, mapping, dict(img_sha256=IMAGE, scripts=SCRIPTS, pool=len(pool), messages=len(rows),
                               menu_calls=menus, other_nonascii=other, txt_bytes=len(text), txt_sha256=TEXT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    for name in ('text', 'map', 'manifest', 'members'):
        parser.add_argument('--'+name, required=True, type=Path)
    args = parser.parse_args()
    paths = preflight_targets([args.text, args.map, args.manifest, args.members], [args.image])
    if len({str(path).casefold() for path in paths}) != 4 or any(not path.parent.is_dir() for path in paths):
        parser.error('Choose four distinct new outputs in existing directories')
    with args.image.open('rb') as stream:
        members, scripts = read_image(stream)
    text, mapping, manifest = extract(scripts)
    for path, content in zip(paths, (text, mapping, manifest, members)):
        write_new(path, content if isinstance(content, bytes) else json.dumps(content, ensure_ascii=False, indent=2).encode())


if __name__ == '__main__':
    main()
