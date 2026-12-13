raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import json, sys, re
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_237ae85d7d'))
raw = (w / 'scriptDatas_Asset.json').read_bytes()
points = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
head = Counter()
samples = []
empty = []
body = []
indent = Counter()
fail = []
for sid, (a, b) in points.items():
    ls = raw[a:b].decode('utf8').split('\n')
    for i, l in enumerate(ls):
        if l.startswith('@@message'):
            d = json.loads(l[l.index('{'):])
            j = i + 1
            txt = []
            while j < len(ls) and ls[j].startswith('\t'):
                txt.append(ls[j][1:])
                j += 1
            s = ''.join(txt)
            lab = d.get('label', '')
            if lab:
                head[s[:1]] += 1
                if s[:1] not in '「『':
                    samples.append((sid, i, lab, s))
            for ln in txt:
                indent[ln[:1]] += 1
            if not s:
                empty.append((sid, i, d))
    print('', end='')
print('named_text_head_counts', head)
print('named_text_nonquote_examples', len(samples))
for x in samples[:30]:
    print(x)
print('empty', len(empty))
print('max source lines indent types', indent.most_common(15))
ordered = sorted(((a, b, k) for k, (a, b) in points.items()))
bad = []
for ix, (a, b, k) in enumerate(ordered):
    prev = 0 if ix == 0 else ordered[ix - 1][1]
    got = raw[prev:a]
    expected = (k + '\n').encode('ascii') if ix == 0 else ('\n__\n' + k + '\n').encode('ascii')
    if got != expected:
        bad.append((k, got[:100], expected[:100]))
print('range_headers_wrong', len(bad), 'tail', repr(raw[ordered[-1][1]:]))
cs = Counter(''.join((raw[a:b].decode('utf8') for a, b in points.values())))
