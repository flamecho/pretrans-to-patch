raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import UnityPy, os
for path in [_ptp_config.value('input_0ba24428f8'), _ptp_config.value('input_91546f388b')]:
    env = UnityPy.load(path)
    for o in env.objects:
        if o.type.name not in ('Font', 'MonoBehaviour'):
            continue
        try:
            d = o.read()
        except Exception:
            continue
        if not hasattr(d, 'm_fontData'):
            continue
        fd = d.m_fontData
        try:
            n = len(fd)
        except Exception:
            n = -1
        chars = getattr(d, 'm_CharacterRects', None)
        print('==', os.path.basename(path), 'pathid', o.path_id, 'm_Name', getattr(d, 'm_Name', ''), 'fontData', n, 'chars', len(chars) if chars else None, 'textures', getattr(d, 'm_textures', None))
        if fd and isinstance(fd, (bytes, bytearray)) and (n > 16):
            print('   head', bytes(fd[:16]).hex())
            open(_ptp_config.value('input_d8fce679be') % (os.path.basename(path), o.path_id), 'wb').write(bytes(fd))
        if chars:
            for i, c in enumerate(chars):
                try:
                    desc = getattr(c, 'm_Description', '')
                    if '333B' in desc.upper() or '13115' in desc:
                        print('   MATCH idx', i, desc, c)
                except Exception:
                    pass
