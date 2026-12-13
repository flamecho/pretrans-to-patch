"""sukisho WF · SCRIPT.CXT -> 成品正文
L0 依据：
  1) .MES <id> <text> = 一条文本记录（CR 自定界）＝一次点击一个文本框
  2) 引擎 InitText #pnum max=4（MAIN.DXR 字面量）＝文本框 4 行；
     记录内 0x20 为行分隔（重排后行宽峰值 56/58/60 半角，最大 4 行）
  3) 名札 【名】 独占第 1 行（有名记录正文最多 3 行，无名最多 4 行）⇒ 名札位，剔除
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, json, io
SRC = _ptp_config.value('input_da4d311c21')
OUT = _ptp_config.value('input_151d77fa98')
data = open(SRC, 'rb').read()
lines = []
stats = {'mes': 0, 'named': 0, 'title': 0, 'select': 0, 'opt': 0, 'empty': 0}
for m in re.finditer(b'\\.(MES|TITLE|SELECT) ', data):
    end = data.find(b'\r', m.start())
    if end < 0:
        continue
    line = data[m.start():end].decode('cp932')
    op = m.group(1).decode()
    body = line[len(op) + 2:]
    num, _, rest = body.partition(' ')
    if op == 'TITLE':
        t = rest.strip('\u3000 ')
        if t:
            lines.append(t)
            stats['title'] += 1
        continue
    if op == 'SELECT':
        opts = [o for o in rest.split(' ') if o]
        lines.extend(opts)
        stats['select'] += 1
        stats['opt'] += len(opts)
        continue
    if not rest.strip():
        stats['empty'] += 1
        continue
    stats['mes'] += 1
    if re.match('^【[^】]{1,24}】', rest):
        stats['named'] += 1
        rest = re.sub('^【[^】]{1,24}】[ \\u3000]*', '', rest)
    segs = [s.lstrip('\u3000') for s in rest.split(' ')]
    t = ''.join(segs).strip('\u3000 ')
    if t:
        lines.append(t)
text = '\n'.join(lines) + '\n'
with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write(text)
print(stats, 'lines', len(lines), 'chars', len(text))
