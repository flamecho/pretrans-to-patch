"""诊断：引号配对 / 记录内是否出现第二个名札 / 空串 / 控制字符"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, collections
DUMPS = _ptp_config.value('input_aa3dd09374')
NAMES = []
for line in open(_ptp_config.value('input_56a2047616'), 'rb').read().decode('cp932').splitlines():
    if ',' in line:
        v = line.split(',', 1)[1].strip()
        if v and v != '名前なし':
            NAMES.append(v)
NAMES += ['#名', '？？？']
NAMES.sort(key=len, reverse=True)
for fn in sorted(os.listdir(DUMPS)):
    if not fn.endswith('.pool1.txt'):
        continue
    lines = open(os.path.join(DUMPS, fn), encoding='utf-8').read().split('\n')
    lines = [x for x in lines if x]
    unbal, second, empty = ([], [], 0)
    plates = collections.Counter()
    for i, s in enumerate(lines):
        body = s.replace('\\n', '')
        if body.count('「') != body.count('」') or body.count('『') != body.count('』'):
            unbal.append((i, s))
        parts = s.split('\\n')
        if parts and parts[0] in NAMES:
            plates[parts[0]] += 1
            rest = parts[1:]
        else:
            rest = parts
        for p in rest:
            for nm in NAMES:
                if p == nm:
                    second.append((i, s))
                    break
    print('%-24s lines=%4d 引号不配对=%d 说明内夹名札行=%d' % (fn, len(lines), len(unbal), len(second)))
    for i, s in unbal[:4]:
        print('    UNBAL %d %r' % (i, s[:90]))
    for i, s in second[:3]:
        print('    PLATE %d %r' % (i, s[:90]))
    print('    plates:', dict(plates.most_common(8)))
