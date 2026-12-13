raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import UnityPy, os
env = UnityPy.load(_ptp_config.value('input_78f8dfa36d'))
font = None
for o in env.objects:
    if o.path_id == 173:
        font = o
        break
d = font.read()
print('attrs:', [a for a in dir(d) if not a.startswith('_')])
fd = d.m_fontData
print('fontData type', type(fd), 'attrs', [a for a in dir(fd) if not a.startswith('_')][:20])
chars = getattr(fd, 'm_chars', None)
print('chars', len(chars) if chars else None)
if chars:
    print('char0 attrs', [a for a in dir(chars[0]) if not a.startswith('_')])
    print('char0', chars[0])
    for i, c in enumerate(chars):
        try:
            desc = str(getattr(c, 'm_description', ''))
        except Exception:
            continue
        for code in (13115, 9829, 9834, 9734, 12290, 9825):
            if 'Code: [%d]' % code in desc:
                print('FOUND code', hex(code), 'idx', i, desc, 'uv=', getattr(c, 'm_uv', None), 'size', getattr(c, 'm_size', None))
