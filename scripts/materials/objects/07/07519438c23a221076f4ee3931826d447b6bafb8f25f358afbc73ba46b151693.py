raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
first_seen = {}
seq = []
for i in range(c.count):
    try:
        d = c.data(i)
    except Exception:
        continue
    if len(d) < 8 or d[:4] in (b'GT1G', b'KTSS', b'CDAR') or d[:2] == b'PK':
        continue
    if b'\x1e\x8b\x05$"' not in d and b'\x1e\xcf\x02\x1e\n' not in d:
        continue
    ins = walk_safe(d)
    for k in range(1, len(ins)):
        off, op, val, txt = ins[k]
        if txt is None:
            continue
        prev = ins[k - 1]
        if prev[1] == 30 and prev[2] == 339346510 and (k >= 2):
            p2 = ins[k - 2]
            if p2[1] == 2:
                tid = p2[2]
                if tid not in first_seen:
                    first_seen[tid] = (i, k)
                    seq.append(tid)
print('first-appearance sequence length:', len(seq), 'distinct IDs:', len(first_seen))
print('first 60:', seq[:60])
KNOWN = [(277, 5, '黄泉比良坂'), (17, 6, '怨霊'), (48, 13, '白龍'), (386, 19, '朔'), (210, 22, '名所焼き'), (224, 23, '妙齢'), (268, 24, '試用期間'), (22, 25, '龍脈'), (381, 30, '及第点'), (282, 36, 'アイスクリン'), (1, 42, 'ダリウス'), (2, 59, 'コハク')]
print()
print('== 已知配对: descSlot vs 首次出现序位 ==')
for tid, slot, name in KNOWN:
    pos = seq.index(tid) if tid in seq else None
    fs = first_seen.get(tid)
    print(f'  {name:12s} ID={tid:4d} descSlot={slot:3d} firstPos={pos} firstEntry={fs}')
