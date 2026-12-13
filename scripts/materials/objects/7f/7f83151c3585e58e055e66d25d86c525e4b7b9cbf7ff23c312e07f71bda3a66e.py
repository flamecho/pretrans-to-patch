raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
body = open(_ptp_config.value('input_e310227f30'), 'rb').read()
pat = re.compile(b'[ -~]{25,}')
hits = [(m.start(), m.group().decode('ascii')) for m in pat.finditer(body)]
print('runs25+', len(hits))
sent = [h for h in hits if h[1].count(' ') > 4]
print('sentence-like', len(sent))
for o, s in sent[:40]:
    print(o, repr(s[:100]))
print('---- longest')
for o, s in sorted(hits, key=lambda x: -len(x[1]))[:20]:
    print(o, len(s), repr(s[:120]))
