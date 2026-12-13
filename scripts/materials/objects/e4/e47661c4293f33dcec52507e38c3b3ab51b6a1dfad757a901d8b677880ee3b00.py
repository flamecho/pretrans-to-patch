# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """クローバー図書館の住人たち (PC-JP / 澪 / System-NNN「NNNLib」系) 全文本提取

链路
  ISO9660 → SETUP.EXE(Inno Setup 5.5.0) → app/{spt/*.spt, spt/*.xtx, init2/*.fxf}
  .spt / .fxf 一律【逐字节 XOR 0xFF】;  .xtx = 明文 cp932

.spt 结构（本作实测，头部四组 count 全部对上）
  0x00 u32=0x20 | 0x10 起 4×(u32 count, u32 base) | 0x30 "SPTHEADER0"
  布局 = [头][指令流][地址表1][消息池1][16 字节桩][地址表2(g1 条)][杂多池(pool2)]
  · 消息池1 = g0 条记录；记录 = [cp932 串][NUL][补齐到 4 字节]
  · 记录内 `<名札>\r
<正文>`；正文内 `\r
` = 框内换行；`#名`/`#姓` = 主角名宏；
    `#［Nよみ］` = 注音
  池1 终点 e 的判据 = 走完 g0 条后紧跟 16 字节桩 `[u32][6666 1][5555 2][4444 N]`；
  池2 起点 = e + 16 + 4*g1。二者均与头部 count 自洽（无枚举）。
"""
    import os, re, struct, sys
    SRC = __import__('os').environ.get('PRETRANS_PATH_44F3DD023232', 'work')
    SPT = os.path.join(SRC, 'spt')
    OUT = __import__('os').environ.get('PRETRANS_PATH_69271250681A', 'input/[PC-JP]クローバー図書館の住人たち.txt')
    ORDER = ['kyoutuu_1_1', 'kyoutuu_1_2', 'map', 'route_1', 'route_2', 'route_3', 'route_4', 'route_5', 'route_6']
    PROTAG_SEI, PROTAG_MEI = ('相川', '千紘')

    def cp932(p):
        return open(p, 'rb').read().decode('cp932')
    PLATES = set()
    for _l in cp932(os.path.join(SPT, 'charaname.xtx')).splitlines():
        if ',' in _l:
            _v = _l.split(',', 1)[1].strip()
            if _v and _v != '名前なし':
                PLATES.add(_v)
    for _l in cp932(os.path.join(SPT, 'namecol.xtx')).splitlines():
        _p = _l.split(' ')
        if _p and _p[0]:
            PLATES.add(_p[0])
    PLATES |= {'#名', '？？？'}
    PLATES.discard('')

    def decrypt(p):
        return bytes((b ^ 255 for b in open(p, 'rb').read()))

    def read_recs(D, o, n):
        out = []
        for _ in range(n):
            j = o
            while j < len(D) and D[j] != 0:
                j += 1
            try:
                out.append(D[o:j].decode('cp932'))
            except UnicodeDecodeError:
                out.append(None)
            o = (j + 4) // 4 * 4
        return (out, o)

    def pool_infos(D):
        g = [struct.unpack_from('<2I', D, 16 + 8 * i) for i in range(4)]
        n0, n1, n2 = (g[0][0], g[1][0], g[2][0])
        start = None
        o = 64
        while o + 4 <= len(D):
            if D[o] == 0:
                o += 4
                continue
            j = o
            while j < len(D) and D[j] != 0:
                j += 1
            try:
                t = D[o:j].decode('cp932')
            except UnicodeDecodeError:
                o += 4
                continue
            if not re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', t):
                o += 4
                continue
            recs, e = read_recs(D, o, n0)
            if all((r is not None for r in recs)) and D[e + 4:e + 8] == b'\x01\x00ff' and (D[e + 8:e + 12] == b'\x02\x00UU') and (D[e + 14:e + 16] == b'DD'):
                start = o
                break
            o += 4
        if start is None:
            raise RuntimeError('pool1 not found')
        recs1, e1 = read_recs(D, start, n0)
        p2 = e1 + 16 + 4 * n1
        recs2, _ = read_recs(D, p2, n2)
        return (recs1, recs2)

    def to_line(raw):
        t = raw
        if '\r\n' in t:
            seg0, rest = t.split('\r\n', 1)
            if seg0 in PLATES:
                t = rest
        parts = t.split('\r\n')
        t = parts[0] + ''.join((p.lstrip('\u3000') for p in parts[1:]))
        t = re.sub('#［[^］]*］', '', t)
        t = t.replace('#姓#名', PROTAG_SEI + PROTAG_MEI)
        t = t.replace('#姓', PROTAG_SEI).replace('#名', PROTAG_MEI)
        return t.strip()
    JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
    AREA = re.compile('^[０-９]+階')
    LABEL_HINT = re.compile('[：＿]|（＋|▲|◆')

    def is_option(t, fname):
        if not t or len(t) > 40:
            return False
        if t[0] in '%★☆' or t[0] in '①②③④⑤⑥⑦⑧⑨':
            return False
        if LABEL_HINT.search(t):
            return False
        if re.search('[0-9A-Za-z_]', t):
            return False
        if fname == 'map' and AREA.match(t):
            return False
        return bool(JP.search(t))

    def pool2_lines(recs, fname):
        """返回 [(kind, text)]，kind ∈ {'title','q','opt'}；按池内出现序。"""
        out = []
        if recs and recs[0] and recs[0].startswith('★'):
            recs = recs[1:]
        if recs:
            out.append(('title', recs[0]))
            recs = recs[1:]
        i = 0
        while i < len(recs):
            t = recs[i]
            if t and t.startswith('%'):
                out.append(('q', t[1:]))
                i += 1
                while i < len(recs) and is_option(recs[i], fname):
                    out.append(('opt', recs[i]))
                    i += 1
            else:
                i += 1
        return out

    def main():
        lines = []
        stat = []
        for name in ORDER:
            D = decrypt(os.path.join(SPT, name + '.spt'))
            recs1, recs2 = pool_infos(D)
            p2 = pool2_lines(recs2, name)
            for kind, t in p2:
                if kind == 'title':
                    lines.append(t)
            body = [to_line(r) for r in recs1]
            body = [b for b in body if b]
            lines.extend(body)
            for kind, t in p2:
                if kind != 'title':
                    lines.append(t)
            stat.append((name, len(body), sum((1 for k, _ in p2 if k == 'q')), sum((1 for k, _ in p2 if k == 'opt'))))
        txt = '\n'.join(lines) + '\n'
        assert '\r' not in txt and '�' not in txt
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
            f.write(txt)
        print('%-12s %6s %5s %5s' % ('file', 'body', 'q', 'opt'))
        for s in stat:
            print('%-12s %6d %5d %5d' % s)
        print('total lines:', len(lines), '->', OUT, os.path.getsize(OUT), 'bytes')
        for pat, label in (('[A-Za-z]', 'ASCII'), ('[\\uff61-\\uff9f]', '半角カナ'), ('[\\ue000-\\uf8ff]', 'PUA'), ('#', '残留#')):
            hit = [x for x in lines if re.search(pat, x)]
            print('%s lines: %d' % (label, len(hit)))
            for x in hit[:5]:
                print('   ', x[:80])
    if __name__ == '__main__':
        main()
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
