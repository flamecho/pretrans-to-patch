# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export indexed Love & Legends Naninovel resources from its Switch NSP.

Checks TitleID, declared NCA size and selected IVFC data-block hashes.
Uses sibling Switch readers and _lib.ukkari.Catalog; never prints keys.
"""
import argparse, contextlib, hashlib, io, json, struct
from pathlib import Path
import nsp_plainromfs as nr
import switch_nca as sn
from _lib.ukkari import Catalog
from Crypto.Cipher import AES
from Crypto.Util import Counter
TITLE_ID = '0100D40026864000'

def unpack(source, keys, out):
    entries = nr.pfs0(str(source))
    program = max((e for e in entries if e[0].endswith('.nca') and 'cnmt' not in e[0]), key=lambda e: e[2])
    tickets = [e for e in entries if e[0].endswith('.tik')]
    if len(tickets) != 1:
        raise ValueError('Expected one ticket')
    with source.open('rb') as f:
        f.seek(tickets[0][1])
        ticket = f.read(tickets[0][2])
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], sn.load_keys(str(keys)), ticket)
    try:
        title = f"{struct.unpack_from('<Q', nca.hdr, 528)[0]:016X}"
        if title != TITLE_ID or nca.hdr[517] != 0 or struct.unpack_from('<Q', nca.hdr, 520)[0] != program[2]:
            raise ValueError('Wrong title, NCA type or size')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('Compressed RomFS is unsupported')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        view = nr.SecView(nca, levels[-1][0])
        bs = 1 << levels[-1][2]
        verified = set()

        def verify(off, size):
            for block in range(off // bs, (off + size - 1) // bs + 1):
                if block in verified:
                    continue
                pos = block * bs
                if not 0 <= pos < levels[-1][1]:
                    raise ValueError('Data block out of range')
                raw = view.read(pos, min(bs, levels[-1][1] - pos))
                digest = hashlib.sha256(raw + b'\x00' * (bs - len(raw))).digest()
                if digest != nca.read(levels[-2][0] + block * 32, 32):
                    raise ValueError('IVFC data block hash mismatch')
                verified.add(block)
        verify(0, 80)
        hdr = struct.unpack('<10Q', view.read(0, 80))
        for i in (1, 3, 5, 7):
            verify(hdr[i], hdr[i + 1])
        files, _ = nr.parse_romfs(view)
        exported = {}

        def export(entry):
            name, off, size = entry
            verify(off, size)
            dest = (out / 'romfs' / name).resolve()
            root = (out / 'romfs').resolve()
            if root not in dest.parents:
                raise ValueError('Unsafe resource path')
            raw = view.read(off, size)
            if len(raw) != size:
                raise ValueError('Truncated resource')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            exported[name] = {'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()}
        essentials = {'Data/StreamingAssets/aa/catalog.json', 'Data/StreamingAssets/aa/settings.json', 'Data/Managed/Metadata/global-metadata.dat', 'Data/resources.assets', 'Data/globalgamemanagers', 'Data/globalgamemanagers.assets', 'Data/ScriptingAssemblies.json'}
        for entry in files:
            name = entry[0]
            if name in essentials or (name.startswith('Data/level') and '.' not in Path(name).name) or (name.startswith('Data/sharedassets') and name.endswith('.assets')):
                export(entry)
        catalog = Catalog(out / 'romfs')
        paths = {p for p in catalog.ids if p.endswith('.nani') or '/Static/' in p or '/Configuration/' in p or ('/Text/' in p)}
        bundles = set(catalog.bundles(paths))
        for entry in files:
            if Path(entry[0]).name in bundles:
                export(entry)
        sid = next((i for i in range(4) if nca.secs[i][1] > nca.secs[i][0] and nca.hdr[1024 + i * 512 + 2] == 1))
        fs = nca.hdr[1024 + sid * 512:1536 + sid * 512]
        start = nca.secs[sid][0]
        high = int.from_bytes(fs[320:328], 'little')

        def read(off, size):
            aligned = off & ~15
            pad = off - aligned
            c = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=high << 64 | start + aligned >> 4))
            nca.f.seek(program[1] + start + aligned)
            return c.decrypt(nca.f.read((pad + size + 15) // 16 * 16))[pad:pad + size]
        po, ps = struct.unpack_from('<QQ', fs, 64)
        h = read(po, 16)
        if h[:4] != b'PFS0':
            raise ValueError('ExeFS PFS0 missing')
        count, ss = struct.unpack_from('<II', h, 4)
        table = read(po + 16, count * 24 + ss)
        strings = table[count * 24:]
        base = po + 16 + count * 24 + ss
        for i in range(count):
            off, size, no, _ = struct.unpack_from('<QQII', table, i * 24)
            if base - po + off + size > ps:
                raise ValueError('ExeFS entry out of range')
            name = strings[no:strings.index(0, no)].decode('utf8')
            if name in {'main', 'main.npdm'}:
                target = out / 'exefs' / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(read(base + off, size))
        meta = {'title_id': title, 'source_bytes': source.stat().st_size, 'program_nca': program[0], 'romfs_files': len(files), 'exported': exported, 'verified_IVFC_blocks': len(verified), 'validation': 'Selected resources and RomFS directory data match IVFC leaf hashes; signatures not assessed'}
        (out / 'unpack_summary.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
        print(json.dumps({k: v for k, v in meta.items() if k != 'exported'}, ensure_ascii=False))
    finally:
        nca.f.close()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--keys', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    unpack(a.source, a.keys, a.out)
if __name__ == '__main__':
    main()
