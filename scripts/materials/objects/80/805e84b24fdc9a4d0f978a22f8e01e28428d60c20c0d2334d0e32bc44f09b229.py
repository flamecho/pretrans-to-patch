"""构建用語辞典 + 名称表 文件"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, re, os
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')

def kana_str_at(d, off, maxlen=40):
    """从 off 读取一个 cp932 串(以00结尾)"""
    e = off
    while e < min(len(d), off + maxlen) and d[e] != 0:
        if 129 <= d[e] <= 159 or 224 <= d[e] <= 239:
            e += 2
        else:
            e += 1
    try:
        return d[off:e].decode('cp932').strip(' ')
    except Exception:
        return None

def parse_term_table(d, base):
    """解析 [u32 hdr][term][hiragana][katakana] 记录表 (0x40 grid)"""
    out = []
    r = 0
    empty = 0
    while True:
        off = base + r * 64
        if off + 64 > len(d):
            break
        rec = d[off:off + 64]
        hdr = rec[0:4]
        term = rec[4:24].split(b'\x00')[0]
        try:
            term_s = term.decode('cp932')
        except Exception:
            term_s = ''
        if hdr[3] == 1 and term_s:
            term_end = 4 + len(term) + 1
            read_s = ''
            for k in range(term_end, 56):
                b = rec[k]
                if 129 <= b <= 131:
                    s = kana_str_at(rec, k, 56 - k)
                    if s:
                        s2 = s.replace(' ', '').replace('\u3000', '')
                        if s2 and re.match('^[\\u3040-\\u309fー]+$', s2) and (len(s2) > len(read_s)):
                            read_s = s2
            out.append((term_s, read_s))
            empty = 0
        else:
            empty += 1
            out.append((None, None))
        r += 1
        if r > 900:
            break
        if empty > 30:
            break
    while out and out[-1][0] is None:
        out.pop()
    return out

def collect_desc_entries(c):
    descs = []
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if len(d) > 4000 or len(d) < 20:
            continue
        if not d.endswith(TAIL):
            continue
        ins = walk_safe(d)
        texts = [x[3].rstrip(b'\x00').decode('cp932', errors='replace') for x in ins if x[3] is not None]
        if len(texts) == 1:
            descs.append(texts[0])
    return descs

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
                t = ''.join(chars)
                t = t.lstrip(' ')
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

def build(game, path, dict_base_anchor, ranges, f):
    c = CDAR(path)
    d = c.data(914 if game == '遥か6本篇' else 1302)
    f.write(f"\n{'=' * 72}\n【{game}】\n{'=' * 72}\n")
    pat = 'ダリウス'.encode('cp932')
    base = d.rfind(pat)
    cand = base - 4
    if d[cand:cand + 3] == b'\x00\x00\x00':
        base = cand
    else:
        k = d.rfind(b'\x00\x00\x00\x01', 0, base)
        base = k if k >= 0 else base
    terms = parse_term_table(d, base)
    nterm = sum((1 for t, _ in terms if t))
    f.write(f'\n■ 用語（見出し語｜読み） — {nterm} 項\n')
    for t, r in terms:
        if t:
            f.write(f'{t}' + (f'｜{r}' if r else '') + '\n')
    descs = collect_desc_entries(c)
    f.write(f'\n■ 用語解説・説明文 — {len(descs)} 件\n')
    for t in descs:
        f.write(clean_message(t) + '\n')
    names = scan_names(d, ranges, [])
    f.write(f'\n■ 名称・タイトル類 — {len(names)} 件\n')
    for t in names:
        f.write(t + '\n')

def main():
    base = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(base, 'out_final', '遥か6DX_用語辞典・名称集.txt')
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        build('遥か6本篇', os.path.join(base, 'romfs/DATA_ORG.BIN'), None, [(0, 1024), (2048, 102336), (127616, 185092)], f)
        build('幻燈ロンド', os.path.join(base, 'upd_romfs/DATA_PK.BIN'), None, [(0, 1024), (2048, 126976), (159744, 226432)], f)
    print('dict file:', out)
    d = open(out, encoding='utf-8-sig').read()
    print('lines:', len(d.split('\n')))
if __name__ == '__main__':
    main()
