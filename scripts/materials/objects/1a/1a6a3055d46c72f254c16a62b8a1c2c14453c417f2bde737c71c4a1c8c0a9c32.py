raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, struct, re
body = open(_ptp_config.value('input_b9d8679331'), 'rb').read()
d = json.load(open(_ptp_config.value('input_5f2ea1a6e9'), encoding='utf-8'))
d.sort(key=lambda r: r[0])

def join_runs(runs):
    out = ''
    for i, r in enumerate(runs):
        if i == 0:
            out = r
            continue
        prev = out
        a = prev[-1]
        b = r[0]
        alnum = lambda c: c.isalnum()
        if alnum(a) or a in '.!?"\')]':
            if alnum(b) or b in '"\'':
                out = prev + ' ' + r
            else:
                out = prev + r
        else:
            out = prev + r
    return out
items = []
for r in d:
    i, p, ln, j, gb, ab, runs = r[:7]
    cid = struct.unpack('<H', body[p:p + 2])[0]
    items.append({'tag': i, 'cid': cid, 'text': join_runs(runs), 'runs': len(runs)})
json.dump(items, open(_ptp_config.value('input_9091bacf58'), 'w', encoding='utf-8'), ensure_ascii=False)
print(len(items))
print(sum((1 for x in items if x['text'].startswith(' ') or x['text'].endswith(' '))))
