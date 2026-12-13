"""dbDictionary.gbin（Otomate NS）用語辞典：一段 NUL 分隔 UTF-8 串流。
记录形如 [yougo_NN][見出し語][読み][解説]（#n=行内换行）。"""
import sys, re

def strings(d):
    out, cur, i, n = ([], bytearray(), 0, len(d))
    while i < n:
        b = d[i]
        if b == 0:
            if cur:
                out.append(cur.decode('utf-8', 'replace'))
                cur = bytearray()
        else:
            cur.append(b)
        i += 1
    return out
if __name__ == '__main__':
    ss = strings(open(sys.argv[1], 'rb').read())
    idx = [k for k, s in enumerate(ss) if re.fullmatch('yougo_\\d+', s)]
    print('strings=%d yougo=%d' % (len(ss), len(idx)))
    for k in idx[:6]:
        print(' ', ss[k], '|', ss[k + 1], '|', ss[k + 2][:20], '|', ss[k + 3][:70])
