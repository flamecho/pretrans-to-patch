"""sukisho2: SCRIPT.CXT -> 全文本（一行 = 一次点击）

结构链：DATA/CAST/SCRIPT.CXT (XFIR/pami 容器, 1,229,482 B)
  -> 266 个 DEMX 成员（[DEMX][u32 size][u32 self_off][bytecode 头]）
  -> 成员内 `\\x00<HEX>,` 长度前缀记录（HEX = 该记录的字节数）
  -> 记录内 CR 分命令行（.MES/.TITLE/.SELECT/.BGM/...）
  -> 行内 0x20 = 文本框内硬折行（合并时删除；段宽硬上限 31 全角）

成行：一条 .MES / .TITLE = 一次点击 = 一行；一次 .SELECT = 选项各占一行。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, re, sys, io, os
SRC = _ptp_config.value('input_a614f82871')
MEMBERS = _ptp_config.value('input_8e2f2aa63b')
OUT = _ptp_config.value('input_23b2a6154d')
NAMEMODE = sys.argv[1] if len(sys.argv) > 1 else 'bare'
TITLES = 'notitle' not in sys.argv
d = open(SRC, 'rb').read()
ents = [(e['off'], e['size']) for e in json.load(open(MEMBERS, encoding='utf-8'))]
pat = re.compile(b'\\x00([0-9A-F]{1,6}),')

def records(o, sz):
    body = d[o + 16:o + 8 + sz]
    out, p, n = ([], 0, len(body))
    while p < n - 2:
        mm = pat.match(body, p)
        if mm:
            T = int(mm.group(1), 16)
            ts = mm.end()
            if T > 0 and ts + T <= n:
                try:
                    t = body[ts:ts + T].decode('cp932')
                except UnicodeDecodeError:
                    t = None
                if t and t.lstrip('\r').startswith('.'):
                    out.append(t)
                    p = ts + T
                    continue
        p += 1
    return out
NAME_RE = re.compile('^(【[^】]{1,20}】)\\s*(.*)$')

def emit_mes(body):
    body = body.replace(' ', '')
    if not body:
        return []
    m = NAME_RE.match(body)
    if m and m.group(2):
        name, rest = (m.group(1), m.group(2))
        if NAMEMODE == 'drop':
            return [rest]
        if NAMEMODE == 'bare':
            return [name.strip('【】') + rest]
    return [body]
items = []
n_mes = n_empty = n_title = n_sel = 0
for o, sz in ents:
    for txt in records(o, sz):
        for ln in txt.split('\r'):
            if not ln:
                continue
            if ln.startswith('*'):
                items.append(('label', ln))
                continue
            cmd, _, rest = ln.partition(' ')
            if cmd == '.MES':
                _id, _, body = rest.partition(' ')
                n_mes += 1
                if not body:
                    n_empty += 1
                    continue
                for x in emit_mes(body):
                    items.append(('mes', x))
            elif cmd == '.TITLE':
                _id, _, body = rest.partition(' ')
                if body:
                    n_title += 1
                    if TITLES:
                        items.append(('title', body.replace(' ', '')))
            elif cmd == '.SELECT':
                _id, _, body = rest.partition(' ')
                if body:
                    n_sel += 1
                    items.append(('select', body.split(' ')))
final, i = ([], 0)
while i < len(items):
    k, v = items[i]
    if k == 'select':
        j = i + 1
        while j < len(items) and items[j][0] == 'label':
            j += 1
        if j < len(items) and items[j][0] == 'select':
            a, b = (v, items[j][1])
            if set(a) & set(b) and (set(a) <= set(b) or set(b) <= set(a)):
                final.append(('select', b if len(b) > len(a) else a))
                i = j + 1
                continue
    final.append((k, v))
    i += 1
lines = []
for k, v in final:
    if k == 'label':
        continue
    if k == 'select':
        lines.extend(v)
    else:
        lines.append(v)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with io.open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
print('MES', n_mes, 'emptyMES', n_empty, 'TITLE', n_title, 'SELECT', n_sel)
print('lines', len(lines), 'chars', sum((len(x) for x in lines)), 'mode', NAMEMODE)
