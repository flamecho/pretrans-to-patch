"""构建 用語辞典 v2：一行 = 【用語】解説文（无读音）。
配对方法：映射条目 = [u32 n][u32 hash×n][u16 idx×n]，
对每个 i，hash hlist[i] 对应条目 -> 用語番号 = uarr[i] - BASE (BASE=483)。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, re, os, sys, json
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
BASE = 483

def table_strings(d, start, end):
    """扫描区间内的可读 cp932 串, 保序去重"""
    out = []
    seen = set()
    i = start
    L = min(end, len(d))
    while i < L - 1:
        b = d[i]
        if 129 <= b <= 159 or 224 <= b <= 239 or 32 <= b <= 126:
            j = i
            ok = True
            chars = []
            while j < L:
                c = d[j]
                if c == 0:
                    break
                if 129 <= c <= 159 or 224 <= c <= 252:
                    if j + 1 >= L:
                        ok = False
                        break
                    pair = d[j:j + 2]
                    try:
                        ch = pair.decode('cp932')
                    except Exception:
                        ok = False
                        break
                    if len(ch) != 1:
                        ok = False
                        break
                    chars.append(ch)
                    j += 2
                elif 32 <= c <= 126:
                    chars.append(chr(c))
                    j += 1
                else:
                    ok = False
                    break
            if ok and chars:
                t = ''.join(chars).lstrip(' ')
                if len(t) >= 2 and 32 <= ord(t[0]) <= 126 and (not 32 <= ord(t[1]) <= 126):
                    t = t[1:]
                if jp_ratio(t) >= 0.5 and t not in seen:
                    if not re.match('^[0-9A-Za-z_\\- ]+$', t):
                        out.append((i, t))
                        seen.add(t)
                i = j + 1
                continue
        i += 1
    return out

def scan_names(d, ranges, out):
    seen = set(out)
    for s, e in ranges:
        for off, t in table_strings(d, s, e):
            if t in seen:
                continue
            if is_noise(t):
                continue
            if re.match('^(ダミー|仮|予備|テスト|札|配信イベント|回想録[0-9０-９]+$|イベント[・_])', t):
                continue
            seen.add(t)
            out.append(t)
    return out

def find_map_entry(c):
    hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
    hset = set(hashes)
    for i in range(c.count):
        o, ds, s = c.entries[i]
        if ds > 2000000:
            continue
        try:
            dd = c.data(i)
        except Exception:
            continue
        if len(dd) < 8:
            continue
        n = struct.unpack_from('<I', dd, 0)[0]
        if not 50 < n < 6000:
            continue
        if 4 + 6 * n != len(dd):
            continue
        hlist = struct.unpack_from(f'<{n}I', dd, 4)
        hit = sum((1 for h in hlist[:300] if h in hset))
        if hit >= 200:
            uarr = struct.unpack_from(f'<{n}H', dd, 4 + 4 * n)
            return (i, hlist, uarr)
    return (None, None, None)

def parse_term_table(d, base):
    """[u32 hdr 00000001][term][...reading...] 0x40 grid. 返回 {tid: term}"""
    out = {}
    start = base - 64 if base >= 64 else base
    r = 0
    while True:
        off = base - 64 + r * 64
        if off + 64 > len(d):
            break
        rec = d[off:off + 64]
        term = rec[4:24].split(b'\x00')[0]
        try:
            term_s = term.decode('cp932')
        except Exception:
            term_s = ''
        if term_s:
            out[r] = term_s
        r += 1
        if r > 900:
            break
    return out

def clean_desc(t):
    return t.replace('\n', '').strip()

def build(game, path, term_entry, ranges, f, report):
    c = CDAR(path)
    d = c.data(term_entry)
    pat = 'ダリウス'.encode('cp932')
    base = d.rfind(pat) - 4
    terms = parse_term_table(d, base)
    f.write(f"\n{'=' * 72}\n【{game}】\n{'=' * 72}\n")
    mi, hlist, uarr = find_map_entry(c)
    hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
    h2e = {}
    for e in range(c.count):
        h2e.setdefault(hashes[e], e)
    e2tid = {}
    if hlist:
        for i in range(len(hlist)):
            e = h2e.get(hlist[i])
            if e is not None:
                e2tid[e] = uarr[i] - BASE

    def desctext(e):
        dd2 = c.data(e)
        ins = walk_safe(dd2)
        recs = [clean_desc(x[3].rstrip(b'\x00').decode('cp932', 'replace')) for x in ins if x[3] is not None]
        recs = [r for r in recs if r]
        if not recs:
            return ''
        return max(recs, key=len)
    de = {}
    for i in range(c.count):
        try:
            dd2 = c.data(i)
        except Exception:
            continue
        if len(dd2) > 4000 or len(dd2) < 20:
            continue
        if not dd2.endswith(TAIL):
            continue
        de[i] = True
    tid2desc = {}
    for e in de:
        tid = e2tid.get(e)
        if tid is None:
            continue
        if tid < 0:
            continue
        if tid in tid2desc:
            report.append((game, 'DUP', tid, e))
            continue
        tid2desc[tid] = e
    items = []
    for tid in sorted(tid2desc):
        t = terms.get(tid)
        if not t:
            continue
        items.append((t, desctext(tid2desc[tid])))
    f.write(f'\n■ 用語（見出し語＋解説） — {len(items)} 項\n')
    for t, desc in items:
        f.write(f'【{t}】{desc}\n')
    cnt = len(items)
    names = scan_names(d, ranges, [])
    f.write(f'\n■ 名称・タイトル類 — {len(names)} 件\n')
    for t in names:
        f.write(t + '\n')
    return (len(tid2desc), cnt)

def main():
    base = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(base, 'out_final', '遥か6DX_用語辞典・名称集.txt')
    report = []
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        build('遥か6本篇', os.path.join(base, 'romfs/DATA_ORG.BIN'), 914, [(0, 1024), (2048, 102336), (127616, 185092)], f, report)
        build('幻燈ロンド', os.path.join(base, 'upd_romfs/DATA_PK.BIN'), 1302, [(0, 1024), (2048, 126976), (159744, 226432)], f, report)
    print('dict file:', out)
    for r in report[:30]:
        print('  report', r)
    d = open(out, encoding='utf-8-sig').read()
    print('lines:', len(d.split('\n')))
if __name__ == '__main__':
    main()
