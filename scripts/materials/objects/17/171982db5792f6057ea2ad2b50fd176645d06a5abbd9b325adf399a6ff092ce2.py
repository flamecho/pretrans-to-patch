"""验证：严格记录头 [0][idx][1][L] 的 4 字段完整匹配 + 行结构分析。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
sys.path.insert(0, 'tools')
import stcm2l_extract as E
d = open('_sw/out/STORY_01/SCRIPT/100.DAT', 'rb').read()

def head4(o):
    """严格：o>=16 且 d[o-16]==0 且 d[o-4]==1，返回 (idx, tag)"""
    if o < 16:
        return None
    e = struct.unpack_from('<I', d, o - 16)[0]
    one = struct.unpack_from('<I', d, o - 4)[0]
    if e == 0 and one == 1:
        return (struct.unpack_from('<I', d, o - 12)[0], struct.unpack_from('<I', d, o - 8)[0])
    return None
for o, L, s, idx in E.scan_strings('_sw/out/STORY_01/SCRIPT/100.DAT'):
    if 343856 <= o <= 345856:
        h = head4(o)
        print('%s  head=%-14s L=%-3d %r' % (hex(o), h, L, s))
