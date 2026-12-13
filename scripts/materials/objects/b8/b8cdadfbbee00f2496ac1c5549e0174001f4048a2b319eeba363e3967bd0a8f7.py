raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
for path, te in (('romfs/DATA_ORG.BIN', 914), ('upd_romfs/DATA_PK.BIN', 1302)):
    c = CDAR(path)
    multi = 0
    total = 0
    samples = []
    for i in range(c.count):
        try:
            dd = c.data(i)
        except Exception:
            continue
        if len(dd) > 4000 or len(dd) < 20:
            continue
        if not dd.endswith(TAIL):
            continue
        ins = walk_safe(dd)
        recs = [x[3].rstrip(b'\x00').decode('cp932', 'replace') for x in ins if x[3] is not None]
        total += 1
        if len(recs) > 1:
            multi += 1
            if len(samples) < 6:
                samples.append((i, [r.replace(chr(10), '') for r in recs]))
    print(f'{path}: total desc={total} multi-record={multi}')
    for i, recs in samples:
        print(f'  entry {i}:')
        for r in recs:
            print(f'    [{len(r)}] {r[:60]}')
