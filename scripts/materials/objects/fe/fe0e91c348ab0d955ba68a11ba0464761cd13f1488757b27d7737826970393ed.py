raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re, collections, math
EXE = _ptp_config.value('input_eae641ac64')
d = open(EXE, 'rb').read()

def ent(b):
    if not b:
        return 0
    c = collections.Counter(b)
    n = len(b)
    return -sum((v / n * math.log2(v / n) for v in c.values()))
secs = [(4096, 3461120, 4096, 798720), (3465216, 5042792, 802816, 1331200), (8511488, 14960, 2134016, 16384), (8527872, 4096, 2150400, 4096), (8531968, 5398528, 2154496, 4096), (13930496, 5894144, 2158592, 5894144), (19824640, 4096, 8052736, 4096)]

def naive(rva):
    for va, vsz, ro, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return ro + (rva - va)
    return None
res = [('EXEC/EXEC', 3468376, 4648610), ('PNG/SPLASH', 8117368, 78617), ('BITMAP/BANNER', 8197044, 9064), ('MENU/SYSTEM', 8497336, 618), ('DIALOG/SYSTEM', 8502492, 1916), ('MANIFEST', 19820074, 1398), ('VERSION', 19819262, 812), ('STRING/1', 8505012, 230), ('BITMAP/SAVEICON', 8206108, 2344), ('PNG/BTN_CHECK', 8116988, 379), ('GRPICON/APP', 19819200, 62)]
for nm, rva, sz in res:
    raw = naive(rva)
    b = d[raw:raw + sz] if raw is not None else b''
    print(f'=== {nm} rva={rva:#x} raw={raw:#x} size={sz} ent={ent(b):.2f}')
    print('   head:', b[:64].hex(' '))
    if nm.startswith('MANIFEST'):
        print('   as utf8:', b[:400].decode('utf-8', 'replace'))
    if nm.startswith('PNG'):
        print('   png sig:', b[:8], '== \\x89PNG?', b[:8] == b'\x89PNG\r\n\x1a\n')
    if nm.startswith('BITMAP'):
        print('   bmp sig:', b[:2], b[:2] == b'BM')
    if nm.startswith('DIALOG') or nm.startswith('MENU'):
        v = struct.unpack_from('<HH', b, 0)
        print('   dlg/menu version words:', [hex(x) for x in v])
    if nm.startswith('VERSION'):
        print('   wLength,wValueLength,wType:', struct.unpack_from('<HHH', b, 0), 'sig:', b[6:22].decode('utf-16-le', 'replace'))
    print()
