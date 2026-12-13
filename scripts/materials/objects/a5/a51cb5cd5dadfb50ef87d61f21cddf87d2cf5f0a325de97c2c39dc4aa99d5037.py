"""修正版消息提取：头部 = [style][FE][00|02|30]。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, os, json, collections

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239
files = sorted(glob.glob(_ptp_config.value('input_1c72daee15')))
msgs = []
HEAD = set([0, 2, 48])
per = collections.Counter()
for fn in files:
    d = open(fn, 'rb').read()
    n = len(d)
    i = 0
    while i < n - 2:
        if d[i + 1] == 254 and d[i] <= 15 and (d[i + 2] in HEAD):
            style = d[i]
            kind = d[i + 2]
            p = i + 3
            cur = []
            while p < n:
                b = d[p]
                if is_lead(b) and p + 1 < n:
                    cur.append('%02x%02x' % (b, d[p + 1]))
                    p += 2
                elif b == 10:
                    if p + 2 < n and d[p + 1] == 0 and (d[p + 2] == 0):
                        p += 3
                        break
                    cur.append('0a')
                    p += 1
                else:
                    break
            if cur:
                msgs.append(cur)
                per[kind] += 1
            i = p
        else:
            i += 1
print('total msgs', len(msgs), 'by kind', dict(per))
json.dump(msgs, open(_ptp_config.value('input_d2855c33e6'), 'w'))
old = json.load(open(_ptp_config.value('input_da49c16ec0'), encoding='utf-8'))
print('old msgs', len(old))
oldset = set()
for m in old:
    oldset.add('\x01'.join(m))
new_extra = [m for m in msgs if '\x01'.join(m) not in oldset]
print('extra new msgs', len(new_extra))
for m in new_extra[:8]:
    print('  ', ''.join(m))
