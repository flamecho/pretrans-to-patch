"""探测 STCM2L 记录头字段，找出 idx 回退的真正语义。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
sys.path.insert(0, 'tools')
import stcm2l_extract as E
for o, L, s, idx in E.scan_strings('_sw/out/STORY_01/SCRIPT/100.DAT'):
    if 343856 <= o <= 344672:
        d = open('_sw/out/STORY_01/SCRIPT/100.DAT', 'rb').read()
        head = struct.unpack_from('<6I', d, o - 24)
        print(hex(o), L, 'idx=%s' % idx, head, repr(s))
