"""在脚本中定位用語記錄 (02 <ID> | 1e 143a044e | 04 <word>) 并 dump 周边指令。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TARGET = 339346510
c = CDAR('romfs/DATA_ORG.BIN')
count = 0
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if dd[:4] in (b'GT1G', b'KTSS', b'CDAR'):
        continue
    if b'\x1e\x8a\x04:\x14' not in dd and struct.pack('<I', TARGET) not in dd:
        continue
    ins = walk_safe(dd)
    for k in range(len(ins)):
        off, op, v, t = ins[k]
        if op == 30 and v == TARGET:
            print(f'=== entry {i} @0x{off:x} ===')
            for m in range(max(0, k - 5), min(len(ins), k + 6)):
                o2, op2, v2, t2 = ins[m]
                mark = '  <== TERMREF' if m == k else ''
                if t2 is not None:
                    s = t2.rstrip(b'\x00').decode('cp932', 'replace').replace('\n', '\\n')
                    print(f'   [+{m - k:+d}] @0x{o2:x} op={op2:#04x} TEXT {s!r}{mark}')
                else:
                    print(f'   [+{m - k:+d}] @0x{o2:x} op={op2:#04x} v=0x{v2:08x} ({v2}){mark}')
            count += 1
            if count >= 4:
                sys.exit(0)
