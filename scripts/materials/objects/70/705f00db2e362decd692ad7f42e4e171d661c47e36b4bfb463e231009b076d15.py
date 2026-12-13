"""sukisho WF · SCRIPT.CXT -> 正文/选项/题卡（记录自定界：CR + 行首点命令）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, sys, json, collections
SRC = _ptp_config.value('input_9a690362f0')
OUT = _ptp_config.value('input_87d52a0005')
data = open(SRC, 'rb').read()
recs = []
for m in re.finditer(b'\\.(MES|TITLE|SELECT) ', data):
    end = data.find(b'\r', m.start())
    if end < 0:
        continue
    line = data[m.start():end].decode('cp932')
    op = m.group(1).decode()
    body = line[len(op) + 2:]
    num, _, rest = body.partition(' ')
    recs.append({'off': m.start(), 'op': op, 'id': int(num), 'rest': rest})
ids = [r['id'] for r in recs if r['op'] == 'MES' or r['op'] == 'TITLE' or r['op'] == 'SELECT']
print('records', len(recs), 'unique ids', len(set(ids)), 'max', max(ids))
missing = [i for i in range(max(ids) + 1) if i not in set(ids)]
print('missing ids', len(missing), missing[:20])
print('dups', [(k, v) for k, v in collections.Counter(ids).items() if v > 1][:20])
for r in recs:
    r['text'] = r['rest']
json.dump(recs, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('written', OUT)
