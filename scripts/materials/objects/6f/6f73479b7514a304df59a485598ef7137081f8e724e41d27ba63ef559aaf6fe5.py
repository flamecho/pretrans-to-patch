"""验证 pre4[0] 的语义：节点 ID vs 续行数据。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
sys.path.insert(0, 'tools')
import stcm2l_extract as E
d = open('_sw/out/STORY_01/SCRIPT/100.DAT', 'rb').read()

def tag(o):
    return struct.unpack_from('<I', d, o - 16)[0]
vals = {}
for o, L, s, idx in E.scan_strings('_sw/out/STORY_01/SCRIPT/100.DAT'):
    if o < 16:
        continue
    t = tag(o)
    vals.setdefault(t, []).append(s)
print('tag 值分布（出现次数降序 top30）:')
for k, v in sorted(vals.items(), key=lambda x: -len(x[1]))[:30]:
    print('  %-10s n=%-4d  e.g. %r' % (k, len(v), v[0][:34]))
