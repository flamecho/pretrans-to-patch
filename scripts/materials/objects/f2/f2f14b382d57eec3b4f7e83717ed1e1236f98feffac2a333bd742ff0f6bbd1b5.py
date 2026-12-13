raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, glob
pats = {'sjis_hira': bytes.fromhex('829f82a082a182a282a382a482a582a682a7'), 'sjis_hira2': bytes.fromhex('82a082a182a282a382a482a582a682a782a8'), 'sjis_hira3': bytes.fromhex('82a082a282a482a682a8'), 'code_hira': bytes.fromhex('8182818481868188818a'), 'code_hira2': bytes.fromhex('818181828183818481858186'), 'uni_be': bytes.fromhex('3042304430463048304a'), 'uni_le': bytes.fromhex('42304430463048304a30'), 'sjis_all': bytes.fromhex('82a082a182a282a382a482a582a682a782a882a9')}
roots = [_ptp_config.value('input_babe8a592c'), _ptp_config.value('input_e54c610d93'), _ptp_config.value('input_b5723f2174')]
files = []
for r in roots:
    for f in glob.glob(r + '/*'):
        if os.path.isfile(f):
            files.append(f)
for f in [_ptp_config.value('input_ca4cbfe60b'), _ptp_config.value('input_b218fa1e9b'), _ptp_config.value('input_38d783b186'), _ptp_config.value('input_84c56be13c')]:
    if os.path.exists(f):
        files.append(f)
seen = set()
for f in files:
    if f in seen:
        continue
    seen.add(f)
    try:
        d = open(f, 'rb').read()
    except Exception:
        continue
    for name, p in pats.items():
        k = d.find(p)
        if k >= 0:
            print('HIT', name, os.path.basename(f), 'at', hex(k))
