"""sukisho White Flower · SCRIPT.CXT DSL 记录扫描（记录自定界：CR + 行首点命令）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, sys, collections
SRC = _ptp_config.value('input_01f367e193')
data = open(SRC, 'rb').read()
recs = []
bad = 0
start = 0
for i, b in enumerate(data):
    if b == 13:
        raw = data[start:i]
        start = i + 1
        if not raw:
            continue
        try:
            line = raw.decode('cp932')
        except UnicodeDecodeError:
            bad += 1
            continue
        if line.startswith('.'):
            recs.append((start - 1 - len(raw), line))
print('CMD lines', len(recs), 'binary segments dropped', bad)
c = collections.Counter((l[1:].split(' ')[0] for _, l in recs))
print(c)
mes = [(o, l) for o, l in recs if l.startswith('.MES ')]
print('MES', len(mes))
ids = []
empty = 0
for o, l in mes:
    parts = l.split(' ', 2)
    ids.append(int(parts[1]))
    if len(parts) < 3 or not parts[2].strip():
        empty += 1
print('id range', min(ids), max(ids), 'unique', len(set(ids)), 'empty', empty)
print('nonmonotonic sample:')
prev = None
cnt = 0
for o, l in mes:
    k = int(l.split(' ', 2)[1])
    if prev is not None and k < prev:
        cnt += 1
        if cnt < 8:
            print(' ', hex(o), prev, '->', k)
    prev = k
print('descending count', cnt)
pat = re.compile('[%\\[\\]{}<>\\\\|`~^*_=]')
weird = collections.Counter()
for o, l in mes:
    body = l.split(' ', 2)[2] if l.count(' ') >= 2 else ''
    for m in pat.finditer(body):
        weird[m.group()] += 1
print('ascii special in MES body', weird)
q = collections.Counter()
for o, l in mes:
    body = l.split(' ', 2)[2] if l.count(' ') >= 2 else ''
    q['「' in body, body.count('「') == body.count('」'), body.count('『') == body.count('』')] += 1
print('quote stats', q)
