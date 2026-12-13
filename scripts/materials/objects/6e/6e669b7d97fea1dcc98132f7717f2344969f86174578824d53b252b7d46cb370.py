"""1) 查几个可疑字节对解码
   2) 扫描全库 [b][B] (B in A0..DF) 模式, 统计前导字节 b 的分布
      —— 若某几个 b 高频, 它们就是"插入假名"操作码; 若平铺, 则该机制不存在
   3) 用长串做 ground truth, 看长串内部是否也出现 [b][B] 模式"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
for h in ('8f8a', 'e98f', '8a81', '9406', '82cd', '82e9', '82c4', '82bd'):
    b = bytes.fromhex(h)
    try:
        print('%s -> %s  (cp932)' % (h, b.decode('cp932')))
    except Exception as e:
        print('%s -> <invalid>' % h)
base = 'out1'
ents = V.entries(base)
n = sum((len(e) for e in ents))
wl = V.whitelist(base, ents, 8, verbose=False)
longpos = []
for e in ents:
    for st, en, t in V.clean_runs(e, 8):
        longpos.append((e, st, en))
print('\n=== 长串(高置信真文本)内部的"孤立 A0..DF 字节"统计 ===')
after = collections.Counter()
before = collections.Counter()
for e, st, en in longpos:
    if en < len(e):
        after[e[en]] += 1
    if st > 0:
        before[e[st - 1]] += 1
print('长串后一字节 top15:', ['%02x:%d' % (k, v) for k, v in after.most_common(15)])
print('长串前一字节 top15:', ['%02x:%d' % (k, v) for k, v in before.most_common(15)])
print('\n=== 全库 [b][B] (B=A0..DF) 模式: 前导 b 分布 ===')
lead = collections.Counter()
tot = 0
for e in ents:
    for i in range(len(e) - 1):
        if 160 <= e[i + 1] <= 223:
            lead[e[i]] += 1
            tot += 1
print('总 %d 次, 前导字节种类 %d' % (tot, len(lead)))
print('top25:', ['%02x:%d' % (k, v) for k, v in lead.most_common(25)])
print('前导字节熵 %.3f (均匀=8.0), 若是"少数操作码"应远小于 8' % -sum((v / tot * __import__('math').log(v / tot, 2) for v in lead.values())))
