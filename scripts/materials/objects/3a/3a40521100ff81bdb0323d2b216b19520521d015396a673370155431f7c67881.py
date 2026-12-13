raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, os, re
files = sorted(glob.glob(_ptp_config.value('input_b096f64414')))

def scan(d):
    best = []
    i = 0
    n = len(d)
    cur = []
    while i < n:
        b = d[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                try:
                    ch = d[i:i + 2].decode('cp932')
                    cur.append(ch)
                    i += 2
                    continue
                except Exception:
                    pass
            if cur:
                best.append(''.join(cur))
                cur = []
            i += 1
        elif 161 <= b <= 223:
            try:
                cur.append(bytes([b]).decode('cp932'))
                i += 1
                continue
            except Exception:
                pass
            if cur:
                best.append(''.join(cur))
                cur = []
            i += 1
        elif 32 <= b <= 126:
            cur.append(chr(b))
            i += 1
        else:
            if cur:
                best.append(''.join(cur))
                cur = []
            i += 1
    if cur:
        best.append(''.join(cur))
    return [s for s in best if len(s) >= 6 and re.search('[ぁ-んァ-ン]', s)]
allhits = []
for fn in files:
    d = open(fn, 'rb').read()
    r = scan(d)
    if r:
        allhits.append((fn, r))
print('files with SJIS-like JP runs:', len(allhits))
for fn, r in allhits[:20]:
    print(os.path.basename(fn), r[:5])
cnt = 0
for fn in files:
    d = open(fn, 'rb').read()
    if d.find('です'.encode('cp932')) >= 0 or d.find('ます'.encode('cp932')) >= 0:
        cnt += 1
print('files containing です/ます (cp932):', cnt)
