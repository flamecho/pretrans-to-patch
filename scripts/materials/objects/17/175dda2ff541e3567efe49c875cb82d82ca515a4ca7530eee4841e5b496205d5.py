raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, collections
HDR = re.compile(b'\\x03[0-9A-F]{20}\\x00[0-9A-F]{3},')

def mes_bodies(p):
    d = open(p, 'rb').read()
    d2 = HDR.sub(b'', d)
    out = []
    for ln in d2.split(b'\r'):
        if not ln:
            continue
        if ln.lower().startswith(b'.mes ') and (not re.search(b'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', ln)):
            s = ln.decode('cp932', 'replace')
            parts = s.split(' ', 2)
            out.append(parts[2] if len(parts) > 2 else '')
    return out
cols = collections.Counter()
other = []
total = 0
for p in ['memorial/CAST/SCRIPT.cxt', 'momate/DATA/CAST/SCRIPT.cxt', 'momate_a/DATA/CAST/SCRIPT.cxt']:
    for b in mes_bodies(_ptp_config.value('input_1f1534ec3e') + p):
        for i, ch in enumerate(b):
            if ch == ' ':
                total += 1
                cols[i % 31] += 1
                nxt = b[i + 1] if i + 1 < len(b) else ''
                if i % 31 not in (27, 28, 29, 30, 0) and nxt != '\u3000':
                    other.append((p, i, b[max(0, i - 8):i + 8]))
print('total spaces', total)
print('col mod31', cols.most_common(12))
print('其他', len(other))
for o in other[:25]:
    print(o)
