raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import os, sys, json, contextlib, io
SKILL = Path(_ptp_config.value('input_ad34eed452'))
sys.path.insert(0, str(SKILL))
import nca_stream_romfs as ns
import struct
src = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(_ptp_config.value('input_2cf3bc3a8c'))
work = Path(sys.argv[1])
out = work / 'source_romfs' / src.stem
os.chdir(_ptp_config.value('input_2898cc2af3'))
ents = ns.parse_pfs0(ns.Src(str(src)))
tik_ent = next((x for x in ents if x[0].lower().endswith('.tik')))
tik = ns.Src(str(src)).read_at(tik_ent[1], tik_ent[2])
ncas = [x for x in ents if x[0].lower().endswith('.nca') and 'cnmt' not in x[0].lower()]
nm, off, size = max(ncas, key=lambda x: x[2])
keys = ns.SN.load_keys(_ptp_config.value('input_b4bb7b46ad'))
with contextlib.redirect_stdout(io.StringIO()):
    nca = ns.Nca(str(src), off, keys, tik)
sid = next((i for i in range(4) if nca.levels[i][0] == b'IVFC'), None)
if sid is None:
    raise RuntimeError('No IVFC/RomFS section')
magic, lv, comp = nca.levels[sid]
doff = lv[5][0]

def aligned_dec(section, offset, size, mode):
    block = offset & ~15
    pad = offset - block
    span = size + pad + 15 & ~15
    return nca._dec(section, block, span, mode)[pad:pad + size]

def valid_header(h, total):
    return h[0] == 80 and h[9] < total and all((h[i] + h[i + 1] <= total for i in (1, 3, 5, 7)))
if comp[0] or comp[1]:
    table = doff + comp[0]
    probes = {mode: aligned_dec(sid, table, 16, mode) for mode in ('hdr', 'p02', 'hdr_rel', 'zero')}
    candidates = {mode: struct.unpack_from('<IQ', blob, 4) for mode, blob in probes.items()}
    valid = {}
    for mode, (blocks, total) in candidates.items():
        if not (0 < blocks < 4096 and total > 0):
            continue
        entries = []
        ok = True
        for b in range(blocks):
            bh = aligned_dec(sid, table + 16384 + b * 16384, 16, mode)
            count = struct.unpack_from('<I', bh, 4)[0]
            if count <= 0 or count > 16384 // 24:
                ok = False
                break
            raw = aligned_dec(sid, table + 16384 + b * 16384 + 16, count * 24, mode)
            entries.extend((struct.unpack_from('<QQII', raw, k * 24) for k in range(count)))
        if ok and entries:
            ordered = sorted(entries)
            sentinel = entries[0][0] == 0 and entries[0][1] == 0 and (entries[0][2] == 0)
            payload = [r for r in ordered if not (r[0] == 0 and r[1] == 0 and (r[2] == 0))] if sentinel else ordered
            ok = ordered[0][0] == 0 and ordered[-1][0] < total and all((typ <= 1 and p > 0 and (p < lv[5][1]) and (sz > 0) and (typ == 1 or p + sz <= lv[5][1]) for _, p, typ, sz in payload))
        valid[mode] = {'ok': ok, 'block_entries': len(entries), 'blocks': blocks, 'uncompressed_bytes': total, 'sample': entries[:2]}
    scheme = next((mode for mode, result in valid.items() if result['ok']), None)
    print('NCA', nm, 'keygen', nca.keygen, 'rights_match', tik[672:688] == nca.rights, 'section', sid, 'levels', lv, 'compression', comp, 'initial_scheme', nca.scheme[sid], 'block_table_probes', candidates, 'validated_tables', valid)
else:
    probes = {mode: aligned_dec(sid, doff, 80, mode) for mode in ('hdr', 'p02', 'hdr_rel', 'zero')}
    headers = {k: struct.unpack_from('<10Q', blob) for k, blob in probes.items()}
    scheme = next((mode for mode, header in headers.items() if valid_header(header, lv[5][1])), None)
    print('NCA', nm, 'keygen', nca.keygen, 'rights_match', tik[672:688] == nca.rights, 'section', sid, 'magic', magic, 'levels', lv, 'compression', comp, 'initial_scheme', nca.scheme[sid], 'romfs_header_first_qwords', {k: list(v[:3]) for k, v in headers.items()})
if scheme is None:
    raise RuntimeError('No supported CTR scheme yielded a valid RomFS header')
nca.scheme[sid] = scheme

def aligned_read(section, offset, size):
    return aligned_dec(section, offset, size, nca.scheme[section])
nca.read = aligned_read
v = ns.SecRomfs(nca, sid)
files, fd = ns.parse_romfs(v)
rows = [{'path': n, 'offset': o, 'size': s} for n, o, s in files]
(work / (src.stem + '_romfs_inventory.json')).write_text(json.dumps({'nsp': str(src), 'nca': nm, 'nca_size': size, 'section': sid, 'romfs_files': len(rows), 'entries': rows}, ensure_ascii=False, indent=2), encoding='utf-8')
for r in rows:
    name = r['path']
    ext = Path(name).suffix.lower()
    if ext in {'.cpk', '.gbin', '.gstr', '.dat', '.cfg', '.ini', '.txt', '.json', '.xml', '.csv'} or any((x in name.lower() for x in ('script', 'database', 'contents'))):
        print(f"{r['size']:>12}  {name}")
    if name in {'CONTENTS/STORY.cpk', 'CONTENTS/SYSTEM.cpk'}:
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('wb') as f:
            for pos in range(0, r['size'], 8 << 20):
                f.write(v.read(r['offset'] + pos, min(8 << 20, r['size'] - pos)))
        print('EXTRACTED', name, r['size'], '->', dest)
print(f'INVENTORY files={len(rows)} NCA={nm} bytes={size} section={sid}')
