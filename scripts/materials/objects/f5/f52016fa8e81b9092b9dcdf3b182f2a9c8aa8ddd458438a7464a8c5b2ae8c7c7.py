"""Export verified uncompressed AdvRun Switch resources and matching ExeFS evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import contextlib
import hashlib
import io
import json
import struct
from pathlib import Path
import makai_adoration_unpack as base
from Crypto.Cipher import AES
from Crypto.Util import Counter

def unpack(source, keys, out, *, title_id):
    base.unpack(source, keys, out, expected_title_id=title_id)
    entries = base.nr.pfs0(str(source))
    program = max((e for e in entries if e[0].endswith('.nca') and 'cnmt' not in e[0]), key=lambda e: e[2])
    ticket_entry = next((e for e in entries if e[0].endswith('.tik')), None)
    with source.open('rb') as src:
        if ticket_entry:
            src.seek(ticket_entry[1])
            ticket = src.read(ticket_entry[2])
        else:
            ticket = None
    with contextlib.redirect_stdout(io.StringIO()):
        nca = base.nr.Nca(str(source), program[1], base.sn.load_keys(str(keys)), ticket)
    try:
        sid = next((i for i in range(4) if nca.secs[i][1] > nca.secs[i][0] and nca.hdr[1024 + i * 512 + 2] == 1))
        fs = nca.hdr[1024 + sid * 512:1536 + sid * 512]
        start = nca.secs[sid][0]
        high = int.from_bytes(fs[320:328], 'little')

        def read(offset, size):
            aligned = offset & ~15
            padding = offset - aligned
            cipher = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=high << 64 | start + aligned >> 4))
            nca.f.seek(program[1] + start + aligned)
            return cipher.decrypt(nca.f.read((padding + size + 15) // 16 * 16))[padding:padding + size]
        pfs_offset, pfs_size = struct.unpack_from('<QQ', fs, 64)
        if pfs_size < 16 or pfs_offset + pfs_size > nca.secs[sid][1] - start:
            raise ValueError('ExeFS PFS0 interval exceeds the section')
        header = read(pfs_offset, 16)
        if header[:4] != b'PFS0':
            raise ValueError('ExeFS PFS0 not found')
        count, string_size = struct.unpack_from('<II', header, 4)
        if 16 + count * 24 + string_size > pfs_size:
            raise ValueError('ExeFS PFS0 table exceeds the declared interval')
        table = read(pfs_offset + 16, count * 24 + string_size)
        strings = table[count * 24:]
        data_offset = pfs_offset + 16 + count * 24 + string_size
        exported = {}
        for i in range(count):
            offset, size, name_offset, _ = struct.unpack_from('<QQII', table, i * 24)
            if name_offset >= string_size or data_offset - pfs_offset + offset + size > pfs_size:
                raise ValueError('ExeFS entry exceeds the PFS0 interval')
            name = strings[name_offset:strings.index(0, name_offset)].decode('utf-8')
            if name not in {'main', 'main.npdm'}:
                continue
            raw = read(data_offset + offset, size)
            target = out / 'exefs' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exported[name] = {'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()}
        manifest = out / 'romfs_index.json'
        meta = json.loads(manifest.read_text(encoding='utf-8'))
        meta['exefs'] = exported
        manifest.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'exefs': exported}, indent=2))
    finally:
        nca.f.close()
