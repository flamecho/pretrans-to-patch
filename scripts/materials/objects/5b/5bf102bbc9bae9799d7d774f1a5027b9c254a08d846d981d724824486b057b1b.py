raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import zlib, re
for p in ('/d/_Trans/tools/patch/PCSG01157/sce_pfs/files.db', '/d/_Trans/tools/patch/PCSG01157/sce_pfs/pflist'):
    raw = open(p, 'rb').read()
    print('===', p, len(raw), 'B')
    try:
        d = zlib.decompress(raw)
        print('  zlib decomp ->', len(d))
    except Exception:
        d = raw
    print([x.decode() for x in re.findall(b'[ -~]{5,}', d)][:80])
