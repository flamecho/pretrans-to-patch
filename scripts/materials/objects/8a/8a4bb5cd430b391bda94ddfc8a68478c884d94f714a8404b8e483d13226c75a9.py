"""バクダン★ハンダン（PSP / STCM2L Oct 7 2010）文本提取 v2

指令流模型（与 キミカレ / いっしょにごはん 同族，本作实测）
  op = [u32 size][payload]
  payload = k×12B 槽 [u32 val][0xff000000][0xff000000]
          + 文本记录 ×m  [0][L/4][1][L][cp932 + NUL pad]
          + 12B 尾 [0][cmd][flag]        ← 记录自定界，j==len(mid) 校验
  cmd 语义（flag 佐证）：
    0xd2 flag=0x1 = 正文片段（续行，不清框）
    0xd3 flag=0x0 = 正文片段 + **框末**（一次点击结束）
    0xd4          = 说话人框开始（带 0/2 槽脸部参数），其后紧跟 1 条短文本＝名札
"""
import os, re, struct, sys, glob, collections
HERO = {'#Name[1]': '稲船', '#Name[2]': '沙希'}
JP = re.compile('[\\u3041-\\u3096\\u30a1-\\u30fa\\u4e00-\\u9fff]')
KANA = re.compile('[\\u3041-\\u3096\\u30a1-\\u30fa]')
TAGS = re.compile('#(?:Name|Color|Scale|Pos|Ruby|Kana|Font|Speed|Wait|SE|Flag|Var|n)\\[[^\\]]*\\]')
LABEL_CMDS = {5, 53, 52}
OPT_CMDS = {231, 230, 234}

def ops_of(d):
    i = d.find(b'CODE_START')
    if i < 0:
        return []
    end = struct.unpack_from('<I', d, 32)[0]
    off = i + 24
    out = []
    while off + 4 <= end and off + 4 <= len(d):
        sz = struct.unpack_from('<I', d, off)[0]
        if sz < 4 or off + sz > len(d):
            break
        out.append(d[off + 4:off + sz])
        off += sz
    return out

def split(p):
    s = 0
    while len(p) - 12 * (s + 1) >= 12:
        w = struct.unpack_from('<III', p, 12 * s)
        if w[1] == 4278190080 and w[2] == 4278190080:
            s += 1
        else:
            break
    rest = p[12 * s:]
    if len(rest) < 12:
        return (s, [], None)
    if struct.unpack_from('<I', rest, len(rest) - 12)[0] != 0:
        return (s, [], None)
    cmd, flag = struct.unpack_from('<II', rest, len(rest) - 8)
    mid = rest[:-12]
    recs, j = ([], 0)
    while j + 16 <= len(mid):
        a, b, c, L = struct.unpack_from('<IIII', mid, j)
        if a == 0 and b == L // 4 and (c == 1) and (4 <= L <= 20000) and (j + 16 + L <= len(mid)):
            recs.append(mid[j + 16:j + 16 + L].split(b'\x00')[0].decode('cp932', 'replace'))
            j += 16 + L
        else:
            break
    if j != len(mid):
        return (s, [], None)
    return (s, recs, (cmd, flag))

def clean(t):
    for k, v in HERO.items():
        t = t.replace(k, v)
    t = TAGS.sub('', t)
    return t.replace('\uf8f2', '').replace('\uf8f3', '').replace('#n', '').strip('\u3000').strip()

def extract(d, stats=None):
    sp = [split(p) for p in ops_of(d)]
    lines, opts = ([], [])
    cur = []
    want_name = False
    skipped = collections.Counter()

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t:
                lines.append(t)
            del cur[:]

    def flush_opts():
        if opts:
            lines.extend(opts)
            del opts[:]
    for i, (s, recs, tg) in enumerate(sp):
        if tg is None:
            want_name = False
            skipped['nontext-op'] += 1
            continue
        cmd, flag = tg
        if cmd == 212:
            flush()
            flush_opts()
            want_name = True
            continue
        if want_name and cmd == 210 and (len(recs) == 1):
            want_name = False
            skipped['name'] += 1
            continue
        want_name = False
        if cmd in OPT_CMDS and s == 2 and (len(recs) == 1):
            flush()
            x = clean(recs[0])
            if x:
                opts.append(x)
            continue
        if cmd in (52, 211) and recs and (recs[0] == 'select'):
            flush()
            flush_opts()
            continue
        if len(recs) != 1 or s > 2 or cmd in LABEL_CMDS:
            skipped['shape:%#x' % cmd] += 1
            continue
        x = clean(recs[0])
        if not x:
            continue
        if x.isascii():
            skipped['ascii'] += 1
            continue
        if cmd == 51 and (not KANA.search(x)):
            skipped['debug'] += 1
            continue
        if cmd == 210:
            cur.append(x)
        elif cmd == 211:
            cur.append(x)
            flush()
            flush_opts()
        else:
            cur.append(x)
            flush()
            flush_opts()
    flush()
    flush_opts()
    if stats is not None:
        stats.update(skipped)
    return lines

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    files = sorted(glob.glob(os.path.join(src, '*.bin')), key=lambda p: int(os.path.basename(p).split('.')[0]))
    out = []
    st = collections.Counter()
    nf = 0
    for p in files:
        d = open(p, 'rb').read()
        if not d.startswith(b'STCM'):
            continue
        ls = extract(d, st)
        if ls:
            nf += 1
            out.extend(ls)
    ded = []
    for s in out:
        if ded and ded[-1] == s:
            continue
        ded.append(s)
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(ded) + '\n')
    print('files', nf, 'lines', len(out), '->dedup', len(ded))
    print('skip', dict(st))
if __name__ == '__main__':
    main()
