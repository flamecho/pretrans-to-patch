raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json

def jis_coord(ch):
    try:
        b = ch.encode('iso2022_jp')
        i = b.find(b'\x1b$')
        if i < 0:
            return None
        body = b[i + 3:]
        if len(body) < 2:
            return None
        r = body[0] - 32
        c = body[1] - 32
        return (r, c)
    except Exception:
        return None
print('亜:', jis_coord('亜'), 'expect (16,1)')
print('あ:', jis_coord('あ'))
print('の:', jis_coord('の'))
table = {}
import unicodedata
cnt = 0
for cp in range(33088, 60160):
    hi = cp >> 8
    lo = cp & 255
    if lo < 64 or lo == 127:
        continue
    try:
        ch = bytes([hi, lo]).decode('cp932')
    except:
        continue
    jc = jis_coord(ch)
    if jc:
        table[jc] = ch
        cnt += 1
print('table entries:', cnt)
rows = {}
maxr = 0
for (r, c), ch in table.items():
    rows.setdefault(r, {})[c] = ch
    maxr = max(maxr, r)
print('max row:', maxr)
for r in [1, 2, 3, 4, 5, 6, 16]:
    cs = rows.get(r, {})
    line = ''.join((cs.get(c, '·') for c in range(1, 95)))
    print(f'row{r:2d}: {line[:60]}')
json.dump({f'{r},{c}': ch for (r, c), ch in table.items()}, open(_ptp_config.value('input_1db047447f'), 'w', encoding='utf-8'), ensure_ascii=False)
