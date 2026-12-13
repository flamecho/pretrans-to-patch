# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export verified Tlicolity Eyes Switch scripts and display configuration."""
import argparse
import contextlib
import hashlib
import io
import json
import struct
from pathlib import Path
import nsp_plainromfs as nr
import switch_nca as sn
from Crypto.Cipher import AES
from Crypto.Util import Counter
TITLE = '010019500DB1E000'

class Reader(nr.Nca):

    def _key(self, ticket):
        self.gen = max(self.hdr[518], self.hdr[544])
        revision = max(self.gen - 1, 0)
        if any(self.rights):
            if ticket is None or ticket[672:688] != self.rights:
                raise ValueError('ticket does not match rights ID')
            return AES.new(bytes.fromhex(self.keys[f'titlekek_{revision:02x}']), AES.MODE_ECB).decrypt(ticket[384:400])
        category = ('application', 'ocean', 'system')[self.hdr[519]]
        kek = bytes.fromhex(self.keys[f'key_area_key_{category}_{revision:02x}'])
        return AES.new(kek, AES.MODE_ECB).decrypt(self.hdr[800:816])

def unpack(source, keys, out):
    entries = nr.pfs0(str(source))
    keyset = sn.load_keys(str(keys))
    hk = bytes.fromhex(keyset['header_key'])
    headers = []
    tickets = []
    with source.open('rb') as src:
        for name, offset, size in entries:
            if offset + size > source.stat().st_size:
                raise ValueError('PFS0 interval exceeds source')
            src.seek(offset)
            if name.endswith('.tik'):
                tickets.append(src.read(size))
            if name.endswith('.nca'):
                hdr = sn.xts_decrypt(hk[:16], hk[16:], 0, src.read(3072))
                assert hdr[512:516] == b'NCA3'
                assert struct.unpack_from('<Q', hdr, 520)[0] == size
                headers.append((name, offset, size, hdr))
    programs = [x for x in headers if x[3][517] == 0]
    if len(programs) != 1:
        raise ValueError('expected one base Program NCA')
    name, offset, size, hdr = programs[0]
    assert f"{struct.unpack_from('<Q', hdr, 528)[0]:016X}" == TITLE
    ticket = next((t for t in tickets if t[672:688] == hdr[560:576]), None)
    with contextlib.redirect_stdout(io.StringIO()):
        nca = Reader(str(source), offset, keyset, ticket)
    try:
        assert struct.unpack_from('<QQ', nca.fsh, 376) == (0, 0)
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        verified = set()

        def verify(level, number):
            if (level, number) in verified:
                return
            start, length, shift = levels[level]
            block = 1 << shift
            relative = number * block
            assert 0 <= relative < length
            data = nca.read(start + relative, min(block, length - relative))
            digest = hashlib.sha256(data + b'\x00' * (block - len(data))).digest()
            if level == 0:
                expected = nca.fsh[200 + number * 32:232 + number * 32]
            else:
                assert number * 32 + 32 <= levels[level - 1][1]
                parent_number = number * 32 // (1 << levels[level - 1][2])
                verify(level - 1, parent_number)
                expected = nca.read(levels[level - 1][0] + number * 32, 32)
            if digest != expected:
                raise ValueError(f'IVFC mismatch: level {level} block {number}')
            verified.add((level, number))

        def checked_read(off, length):
            if length:
                assert off + length <= levels[-1][1]
                block = 1 << levels[-1][2]
                for number in range(off // block, (off + length - 1) // block + 1):
                    verify(5, number)
            return nca.read(levels[-1][0] + off, length)

        class View:
            read = staticmethod(checked_read)
        view = View()
        files, data_base = nr.parse_romfs(view)
        h = struct.unpack('<10Q', view.read(0, 80))
        assert h[0] == 80
        meta = view.read(h[7], h[8])
        linear = []
        pos = 0
        while pos < len(meta):
            _, _, off, length, _, nl = struct.unpack_from('<IIQQII', meta, pos)
            nm = meta[pos + 32:pos + 32 + nl].decode('utf-8')
            linear.append((nm, data_base + off, length))
            pos += 32 + (nl + 3) // 4 * 4
        assert pos == len(meta)
        assert {(o, s) for _, o, s in files} == {(o, s) for _, o, s in linear}
        selected = []
        for path, off, length in files:
            relevant = path.endswith(('/common/script.memfs', '/common/script.membody', '/common/app_info.rson', '/font/command_display_gaiji.memfs', '/font/command_display_gaiji.membody', '/image/ui.memfs', '/image/ui.membody'))
            if not relevant:
                continue
            target = (out / 'romfs' / path).resolve()
            assert (out / 'romfs').resolve() in target.parents
            data = view.read(off, length)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            selected.append({'path': path, 'bytes': length, 'sha256': hashlib.sha256(data).hexdigest()})
        sid = next((i for i in range(4) if hdr[1024 + i * 512 + 2] == 1 and nca.secs[i][1] > nca.secs[i][0]))
        fs = hdr[1024 + sid * 512:1536 + sid * 512]
        start = nca.secs[sid][0]
        high = int.from_bytes(fs[320:328], 'little')

        def exread(off, length):
            aligned = off & ~15
            pad = off - aligned
            iv = high << 64 | start + aligned >> 4
            cipher = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=iv))
            nca.f.seek(offset + start + aligned)
            return cipher.decrypt(nca.f.read((pad + length + 15) // 16 * 16))[pad:pad + length]
        pfs_off, pfs_size = struct.unpack_from('<QQ', fs, 64)
        ph = exread(pfs_off, 16)
        assert ph[:4] == b'PFS0'
        count, nsz = struct.unpack_from('<II', ph, 4)
        pt = exread(pfs_off + 16, count * 24 + nsz)
        names = pt[count * 24:]
        pbase = pfs_off + 16 + count * 24 + nsz
        for i in range(count):
            off, length, noff, _ = struct.unpack_from('<QQII', pt, i * 24)
            nm = names[noff:names.index(0, noff)].decode()
            if nm in {'main', 'main.npdm'}:
                target = out / 'exefs' / nm
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(exread(pbase + off, length))
        manifest = {'title_id': TITLE, 'source': str(source.resolve()), 'source_bytes': source.stat().st_size, 'program': name, 'romfs_files': len(files), 'orphan_files': 0, 'files': files, 'selected': selected, 'verified_IVFC_blocks': len(verified), 'validation': 'PASS'}
        (out / 'romfs_index.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({k: v for k, v in manifest.items() if k not in {'files', 'selected'}}, ensure_ascii=False))
        print('exported', len(selected))
    finally:
        nca.f.close()
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--keys', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    a = p.parse_args()
    unpack(a.source, a.keys, a.out)
