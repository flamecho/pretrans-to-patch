"""STCM2 (Minku 06.0) 文本抽取 —— ふしぎ遊戯 玄武開伝 外伝 鏡の巫女 (PSP)

节点格式（实证）：[u32 id][u32 n][u32 size][n × 12B 参数][u32 0][载荷...]
字符串载荷 = [u32 dwords][u32 type=1][u32 bytelen][cp932 + NUL + pad4]
节点 id 语义（据节点序列实证）：
  0x118 正文行      0x119 等待点击（一框结束）   0x11a 名札（独立名字窗，丢弃）
  0x11b 选项        0x11c 'select'              0x124 章题卡（直接上屏）
  0x1e3 人物辞典解说 0x16c 辞典章节头(角色 id)    0x7   辞典分段
⇒ 一行 = 两次 0x119 之间的全部 0x118 行（同框软换行合并）
"""
import struct, sys, os
EXCLUDE = {51}
TAGMAP = {'#Name[1]': '奥田', '#Name[2]': '多喜子'}
GLOSS_NAME = {'uruki': '女宿（うるき）', 'tomite': '虚宿（とみて）', 'hikitsu': '斗宿（ひきつ）', 'shigi': '紫義', 'shura': '修羅', 'takumi': '匠', 'takiko': '多喜子', 'mother': '母親'}

def walk(o):
    i = o.find(b'CODE_START_')
    p = i + 16
    hi = o.find(b'EXPORT_DATA')
    if hi < 0:
        hi = len(o)
    while p + 12 <= hi:
        a, b, c = struct.unpack_from('<III', o, p)
        if c < 12 or p + c > hi or c % 4 or (b > 65536):
            p += 4
            continue
        yield (p, a, b, c)
        p += c

def strings(o, lo, hi):
    out = []
    p = lo
    while p + 12 <= hi:
        a, b, c = struct.unpack_from('<III', o, p)
        if b == 1 and a == c // 4 and c and (c % 4 == 0) and (4 <= c <= 1024):
            s = o[p + 12:p + 12 + c].rstrip(b'\x00')
            try:
                t = s.decode('cp932')
            except UnicodeDecodeError:
                t = None
            if t and (not any((ord(ch) < 32 for ch in t))):
                out.append(t)
                p += 12 + c
                continue
        p += 4
    return out

def conv(t):
    for k, v in TAGMAP.items():
        t = t.replace(k, v)
    return t

def main(outpath):
    rows = [l.split() for l in open('dec/index.txt', encoding='utf-8').read().splitlines()[1:]]
    rows = [r for r in rows if r[6] in ('dec', 'plain')]
    rows.sort(key=lambda r: (int(r[0]), int(r[1])))
    body, gloss = ([], [])
    for r in rows:
        if int(r[1]) in EXCLUDE:
            continue
        f = 'dec/d%d_%05d_%03d.bin' % (int(r[0]), int(r[1]), int(r[4]))
        if not os.path.exists(f):
            continue
        o = open(f, 'rb').read()
        nodes = list(walk(o))
        isgloss = any((a == 483 for _, a, _, _ in nodes))
        buf = []

        def flush():
            if buf:
                t = ''.join(buf).strip('\u3000 ')
                if t:
                    body.append(t)
                buf.clear()
        cur_char, page = (None, [])
        for p, a, b, c in nodes:
            ss = strings(o, p + 12, p + c)
            if a == 483:
                page.append(conv(''.join(ss)))
                continue
            if isgloss and a == 7:
                if page:
                    gloss.append((cur_char, ''.join(page)))
                page = []
                continue
            if isgloss and a == 364:
                if page:
                    gloss.append((cur_char, ''.join(page)))
                page = []
                cur_char = ss[0] if ss else None
                continue
            if a == 280:
                buf.append(conv(''.join(ss)))
                continue
            if a == 281:
                flush()
                continue
            if a == 282:
                flush()
                continue
            if a == 283:
                flush()
                t = conv(''.join(ss)).strip('\u3000 ')
                if t:
                    body.append(t)
                continue
            if a == 292:
                flush()
                t = conv(''.join(ss)).strip('\u3000 ')
                if t:
                    body.append(t)
                continue
            flush()
        flush()
        if page:
            gloss.append((cur_char, ''.join(page)))
    lines = list(body)
    if gloss:
        agg = []
        for k, t in gloss:
            if not t:
                continue
            if agg and agg[-1][0] == k:
                agg[-1][1] += t
            else:
                agg.append([k, t])
        lines.append('用語辞典')
        for k, t in agg:
            lines.append('【%s】%s' % (GLOSS_NAME.get(k, k or ''), t))
    txt = '\n'.join(lines) + '\n'
    with open(outpath, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write(txt)
    print('lines', len(lines), 'chars', len(txt), 'gloss', len(gloss))
if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'out.txt')
