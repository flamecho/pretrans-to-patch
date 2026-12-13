"""验证：用「是否有记录头 [0][idx][1]」来判定消息行首。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
sys.path.insert(0, 'tools')
import stcm2l_extract as E
d = open('_sw/out/STORY_01/SCRIPT/100.DAT', 'rb').read()

def has_rec_head(o):
    if o < 12:
        return None
    e = struct.unpack_from('<I', d, o - 12)[0]
    one = struct.unpack_from('<I', d, o - 4)[0]
    if e == 0 and one == 1:
        return struct.unpack_from('<I', d, o - 8)[0]
    return None
for o, L, s, idx in E.scan_strings('_sw/out/STORY_01/SCRIPT/100.DAT'):
    if 343856 <= o <= 345856:
        print('%s  hdr=%-5s L=%-3d %r' % (hex(o), has_rec_head(o), L, s))
