raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, struct, re
body = open(_ptp_config.value('input_fd7befffcc'), 'rb').read()
d = json.load(open(_ptp_config.value('input_db489c36c5'), encoding='utf-8'))
d.sort(key=lambda r: r[0])

def join_runs(runs):
    out = ''
    for i, r in enumerate(runs):
        if i == 0:
            out = r
            continue
        prev = out
        if prev.endswith(' ') or prev.endswith('-') or r.startswith(' '):
            out = prev + r
        else:
            out = prev + ' ' + r
    return out
items = []
for r in d:
    i, p, ln, j, gb, ab, runs = r[:7]
    cid = struct.unpack('<H', body[p:p + 2])[0]
    items.append({'tag': i, 'cid': cid, 'text': join_runs(runs), 'runs': len(runs)})
json.dump(items, open(_ptp_config.value('input_478989a0a3'), 'w', encoding='utf-8'), ensure_ascii=False)
print(len(items))
print(sum((1 for x in items if x['text'].startswith(' ') or x['text'].endswith(' '))))
