"""检查 .l 字库支持集 对 常见垃圾字 的覆盖情况"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, os, sys, io, collections

def load(base, fn):
    p = os.path.join(base, fn)
    d = open(p, 'rb').read()
    rec = [struct.unpack('<6H', d[o:o + 12]) for o in range(8, len(d) - 11, 12)]
    return rec
base = sys.argv[1] if len(sys.argv) > 1 else 'out1'
SUP = set()
info = {}
for fn in ('FontData.l', 'FullFontData.l', 'IndDivFontData.l'):
    p = os.path.join(base, fn)
    if not os.path.exists(p):
        continue
    r = load(base, fn)
    s = set((chr(v[0]) for v in r if v[0]))
    info[fn] = len(s)
    SUP |= s
print('字库支持集:', info, '并集', len(SUP))
junk = '褜栽髜朋昶圏謔漉ⅣＥＭ'
print('\n-- 垃圾字是否在支持集 --')
for c in junk:
    print('   %s U+%04X %s' % (c, ord(c), 'IN' if c in SUP else '--'))
test = 'こんにちは。何をお探しですか？申し訳ありません物語が進行します選ぶ重要依頼'
miss = [c for c in test if c not in SUP]
print('\n-- 测试句缺失字:', miss if miss else '无')
with io.open('supchars.txt', 'w', encoding='utf-8') as f:
    f.write(''.join(sorted(SUP)))
print('\n已写出 supchars.txt')
n = 0
tot = 0
for cp in range(19968, 40959):
    tot += 1
    if chr(cp) in SUP:
        n += 1
print('CJK 基本区覆盖: %d / %d = %.1f%%' % (n, tot, 100.0 * n / tot))
