"""核对假设：atlas cell = 码下标 i + 132。
列出 i=120..230 对应「SJIS 全形双字节字符按码序去空洞列表」的字符。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
tbl = []
for lead in range(129, 253):
    for trail in range(64, 253):
        b = bytes([lead, trail])
        try:
            s = b.decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append((lead, trail, s))
print('total sjis 2byte chars =', len(tbl))
idx = {}
for k, (l, t, s) in enumerate(tbl):
    idx.setdefault(s, k)
for ch in 'あぃいぅぇぉかがきぎくぐけげこごさざしじすずせぜそぞただちぢっつづてでとどなにぬねの':
    if ch in idx:
        k = idx[ch]
        print('%s  listidx=%d  gamecode_if_offset=%04X (i=%d)  cell=%d (r%d c%d)' % (ch, k, k - 80 + 33024 if False else 0, k, k + 80, (k + 80 + 132) // 64, (k + 80 + 132) % 64))
print()
print('--- 假设: 列表下标 = i + 80  =>  listidx = gamecodeindex + 80 ---')
for ch in 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん':
    k = idx.get(ch)
    if k is None:
        print(ch, 'N/A')
        continue
    i = k - 80
    cell = i + 132
    print('%s  listidx=%3d  gamecode i=%3d (0x%02X%02X)  cell=%4d  r%dc%d' % (ch, k, i, 129 + i // 256, i % 256, cell, cell // 64, cell % 64))
