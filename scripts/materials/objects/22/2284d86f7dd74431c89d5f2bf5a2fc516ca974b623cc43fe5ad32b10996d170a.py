"""Read source title/version and the original NSO without exporting media."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
import hashlib
import json
from pathlib import Path
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path[:0] = [_ptp_config.value('input_2309d2a39a'), _ptp_config.value('input_c207cca8c2')]
import bktr_romfs as B
from nca_stream_romfs import parse_xci
from nso_x import lz4_block

def pfs(nca, sid):
    fs = nca.fsh[sid]
    off, length = struct.unpack_from('<QQ', fs, 64)
    assert off + length <= nca.section_size(sid) and length >= 16
    keys = list(nca.keys_by_sec.values()) + nca.alt_keys
    if fs[4] == 1:

        class Plain:

            def read(self, rel, size):
                return nca._read_raw(nca.secs[sid][0] + rel, size)
        reader = Plain()
        head = reader.read(off, 16)
        assert head[:4] == b'PFS0', 'Plain PFS0 signature mismatch'
    else:
        for key in dict.fromkeys(keys):
            reader = B.SecReader(nca, sid, key=key)
            head = reader.read(off, 16)
            if head[:4] == b'PFS0':
                break
        else:
            raise ValueError(('No valid PFS0 section', sid, fs[4], off, length))
    count, ss = struct.unpack_from('<II', head, 4)
    assert 16 + 24 * count + ss <= length
    tab = reader.read(off + 16, count * 24 + ss)
    strings = tab[24 * count:]
    start = off + 16 + 24 * count + ss
    entries = {}
    for i in range(count):
        rel, size, np, _ = struct.unpack_from('<QQII', tab, i * 24)
        assert np < len(strings) and start - off + rel + size <= length
        name = strings[np:strings.index(0, np)].decode('utf-8')
        entries[name] = (start + rel, size)
    return (reader, entries)

def main():
    source, = list((WORK / 'source').glob('*.xci'))
    entries = parse_xci(str(source))
    keys = B.load_keys(_ptp_config.value('input_2909ee04f6'))
    report = {'xci_bytes': source.stat().st_size, 'ncas': [], 'cnmt': []}
    for name, off, size in entries:
        if not name.endswith('.nca'):
            continue
        nca = B.Nca(str(source), keys, off=off, size=size)
        try:
            kind = nca.hdr[517]
            item = {'name': name, 'title_id': f'{nca.title_id:016X}', 'content_type': kind, 'bytes': size}
            report['ncas'].append(item)
            if kind not in (0, 1):
                continue
            for sid, (start, end) in enumerate(nca.secs):
                if not end > start or nca.fsh[sid][2] != 1:
                    continue
                reader, files = pfs(nca, sid)
                if kind == 1:
                    for fn, (fp, fl) in files.items():
                        if fn.endswith('.cnmt'):
                            blob = reader.read(fp, fl)
                            tid, version = struct.unpack_from('<QI', blob)
                            report['cnmt'].append({'member': fn, 'title_id': f'{tid:016X}', 'version': version, 'type': blob[12]})
                elif 'main' in files:
                    fp, fl = files['main']
                    raw = reader.read(fp, fl)
                    assert raw[:4] == b'NSO0'
                    (WORK / 'main').write_bytes(raw)
                    flags = struct.unpack_from('<I', raw, 12)[0]
                    segments = []
                    for k in range(3):
                        fo, mo, sz = struct.unpack_from('<III', raw, 16 + k * 16)
                        cs = struct.unpack_from('<I', raw, 96 + k * 4)[0]
                        packed = raw[fo:fo + (cs if flags & 1 << k else sz)]
                        block = lz4_block(packed, sz) if flags & 1 << k else packed
                        assert len(block) == sz
                        digest = hashlib.sha256(block).digest()
                        if flags & 8 << k:
                            assert digest == raw[160 + k * 32:192 + k * 32]
                        segments.append((mo, block))
                    flat = bytearray(max((a + len(b) for a, b in segments)))
                    for a, b in segments:
                        flat[a:a + len(b)] = b
                    (WORK / 'main.flat').write_bytes(flat)
                    report['main'] = {'sha256': hashlib.sha256(raw).hexdigest(), 'flat_sha256': hashlib.sha256(flat).hexdigest(), 'build_id': raw[64:96].hex().upper(), 'nso_segment_hashes_checked': True}
        finally:
            nca.f.close()
    assert report['cnmt'] and report['main']
    (WORK / 'source_identity.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
