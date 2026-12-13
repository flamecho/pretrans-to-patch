"""打印锚点 desc 条目全文 + 头部字节，验证锚点正确性，并寻找条目内是否含 termID。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
MANUAL = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
c = CDAR('romfs/DATA_ORG.BIN')
d914 = c.data(914)

def termname(tid):
    off = 102336 + (tid - 1) * 64
    rec = d914[off:off + 64]
    return rec[4:24].split(b'\x00')[0].decode('cp932', 'replace')
for e in sorted(MANUAL):
    tid = MANUAL[e]
    try:
        dd = c.data(e)
    except Exception as ex:
        print(f'entry {e}: ERR {ex}')
        continue
    ins = walk_safe(dd)
    texts = [x[3].rstrip(b'\x00').decode('cp932', errors='replace') for x in ins if x[3] is not None]
    head = ' '.join((f'{b:02x}' for b in dd[:16]))
    print(f'=== entry {e}  term={termname(tid)}(ID{tid})  len={len(dd)} ===')
    print(f'    head: {head}')
    for t in texts:
        print(f'    |{t}|')
    print()
