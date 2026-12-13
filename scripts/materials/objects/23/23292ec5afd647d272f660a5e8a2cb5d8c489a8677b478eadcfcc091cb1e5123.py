# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
《逢魔が刻 ～かくりよの縁～》本編 ADV シナリオ抽出 (NML スクリプト)

SoundSysMSG.dat = 943 個の NML スクリプトブロック (scene, id 10001–95008)。
  レコード = 0xFF <u8 全長> <operand...>
  テキスト = 0x00 以外の連続バイト。**cp932 の各バイトを 0xFF で XOR** したもの
            (= 本来のバイトの bitwise NOT)。
  オペコード (operand 先頭 u16):
    0x0003 … テキストボックス開始 (= 1 クリック)。出現 28,499 回 (story.dat と一致)
    0x00d5 … 主人公名の差し込み。flag(末尾 u16) 0x0000 = 姓「榊」 / 0x0001 = 名「水緒」
    0x00cc … ボックス内の表示行
用法: python ouma_story.py <SoundSysMSG.dat> <out.txt>
"""
import re
import struct
import sys
SURNAME = '榊'
GIVEN = '水緒'
MARK = '蝀蝁蝅'
PUA = re.compile('[\\uf8f0-\\uf8ff]')
CTRL = re.compile('[\\x00-\\x1f]')
MARKERS = set('㊤㊥㊦\uf8f0\uf8f1\uf8f2\uf8f3\uf8f4\uf8f5\uf8f6\uf8f7\uf8f8\uf8f9\uf8fa\uf8fb\uf8fc\uf8fd\uf8fe\uf8ff蝀蝁蝂蝃蝄蝅蝆蝇蝈蝉蝊蝋蝌蝍蝎蝏')

def decode(b):
    return bytes((v ^ 255 for v in b)).decode('cp932', 'replace')

def tokenize(d, off, lim):
    out = []
    p = off
    while p < lim:
        if d[p] == 255 and p + 1 < lim:
            L = d[p + 1]
            if 2 <= L <= 200 and p + L <= lim:
                out.append(('C', d[p + 2:p + L]))
                p += L
                continue
            p += 1
            continue
        if d[p] == 0:
            p += 1
            continue
        s = p
        while p < lim and d[p] != 255:
            p += 1
        out.append(('T', d[s:p]))
    return out
DASH = '―'

def clean(s):
    s = s.replace('㊤', DASH).replace('㊥', DASH).replace('㊦', DASH)
    s = ''.join((c for c in s if c not in MARKERS))
    s = PUA.sub('', s)
    s = CTRL.sub('', s)
    return s.replace('\u3000', ' ')

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    d = open(src, 'rb').read()
    ds, cnt = struct.unpack_from('<II', d, 0)
    ents = sorted([struct.unpack_from('<II', d, 8 + i * 8) for i in range(cnt)], key=lambda x: x[1])
    lims = [e[1] for e in ents] + [len(d)]
    lines = []
    for k, (iid, off) in enumerate(ents):
        ts = tokenize(d, off, lims[k + 1])
        box = []
        started = False
        nameflags = []

        def flush_name():
            for fl in nameflags:
                box.append(SURNAME if fl == 0 else GIVEN)
            del nameflags[:]
        for t in ts:
            if t[0] == 'C':
                if len(t[1]) < 2:
                    continue
                op = struct.unpack_from('<H', t[1])[0]
                if op == 3:
                    flush_name()
                    if started:
                        lines.append(''.join(box))
                    box = []
                    started = True
                elif op == 213 and started and (len(t[1]) >= 8):
                    nameflags.append(struct.unpack_from('<H', t[1], 6)[0])
                else:
                    flush_name()
                continue
            if started:
                flush_name()
                box.append(decode(t[1]))
        flush_name()
        if started:
            lines.append(''.join(box))
    out = []
    for s in lines:
        s = clean(s)
        if s.strip():
            out.append(s)
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('textboxes=%d  non-empty lines=%d  ->  %s' % (len(lines), len(out), dst))
if __name__ == '__main__':
    main()
