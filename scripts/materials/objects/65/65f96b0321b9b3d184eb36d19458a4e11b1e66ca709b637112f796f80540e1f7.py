raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
p = _ptp_config.value('input_8f462c8d5c')
f = open(p, 'rb')

def sector(lba, n=1):
    f.seek(lba * 2048)
    return f.read(2048 * n)

def walk(lba, path='', depth=0):
    d = sector(lba)
    off = 0
    while off < 2048:
        L = d[off]
        if L == 0:
            off = (off // 2048 + 1) * 2048
            if off >= 2048:
                break
            continue
        rec = d[off:off + L]
        ext = struct.unpack('<I', rec[2:6])[0]
        size = struct.unpack('<I', rec[10:14])[0]
        flags = rec[25]
        nlen = rec[32]
        name = rec[33:33 + nlen]
        if name in (b'\x00', b'\x01'):
            off += L
            continue
        nm = name.decode('cp932', 'replace')
        if ';' in nm:
            nm = nm.split(';')[0]
        print(f"{'  ' * depth}{nm}  lba={ext} size={size} {('DIR' if flags & 2 else '')}")
        if flags & 2 and depth < 3:
            walk(ext, path + '/' + nm, depth + 1)
        off += L
root = None
for lba in (16, 17, 18):
    d = sector(lba)
    if d[0] == 1:
        root = struct.unpack('<I', d[156 + 2:156 + 6])[0]
        print('PVD at', lba, 'root lba', root)
        break
walk(root)
