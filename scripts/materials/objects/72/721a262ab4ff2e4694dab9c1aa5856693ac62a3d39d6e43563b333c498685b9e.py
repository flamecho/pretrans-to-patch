raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, struct
EXE = _ptp_config.value('input_8f9b38f689')
d = open(EXE, 'rb').read()
print('size', len(d))
for sig, nm in [(b'\x89PNG\r\n\x1a\n', 'PNG'), (b'IHDR', 'IHDR'), (b'\x00\x00\x01\x00', 'ICOres'), (b'BM', 'BM'), (b'OggS', 'OggS'), (b'RIFF', 'RIFF'), (b'MALIE', 'MALIE'), (b'BGM', 'BGM'), (b'GF_', 'GF_'), (b'LZD', 'LZD')]:
    pos = [m.start() for m in re.finditer(re.escape(sig), d)]
    print(f'  {nm:8} count={len(pos)} first={[hex(x) for x in pos[:8]]}')
for kw, enc in [('g_index', 'utf-16-le'), ('g_index', 'cp932'), ('MALIE_NAME', 'ascii'), ('_ms_message', 'ascii')]:
    b = kw.encode(enc) if enc != 'ascii' else kw.encode()
    print(f'  {kw}/{enc}: {d.count(b)}')
secs = [(4096, 3461120, 4096, 798720), (3465216, 5042792, 802816, 1331200), (8511488, 14960, 2134016, 16384), (8527872, 4096, 2150400, 4096), (8531968, 5398528, 2154496, 4096), (13930496, 5894144, 2158592, 5894144), (19824640, 4096, 8052736, 4096)]

def naive(rva):
    for va, vsz, ro, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return ro + (rva - va)
    return None
leaves = [('EXEC/EXEC', 3468376, 4648610), ('PNG/SPLASH', 8117368, 78617), ('BITMAP/BANNER', 8197044, 9064), ('BITMAP/SAVEICON', 8206108, 2344), ('PNG/BTN_CHECK', 8116988, 379), ('MENU/SYSTEM', 8497336, 618), ('DIALOG/SYSTEM', 8502492, 1916), ('STRING/1', 8505012, 230), ('ICON/4', 19548824, 270376), ('MANIFEST', 19820074, 1398), ('VERSION', 19819262, 812), ('GRPICON/APP', 19819200, 62)]
print('=== leaf magic check ===')
for nm, rva, sz in leaves:
    o = naive(rva)
    b = d[o:o + 16]
    print(f"  {nm:18} raw={o:#x} head={b.hex(' ')}")
