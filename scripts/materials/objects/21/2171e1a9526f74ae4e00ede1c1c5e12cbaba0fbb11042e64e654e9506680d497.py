"""sukisho3 成品构建：Director 8.5 cast (SCRIPT.CXT) -> 文本 DSL -> 一行一次点击"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re, os, sys
SRC = _ptp_config.value('input_57e7403d13')
OUT = _ptp_config.value('input_c3f294762c')
d = open(SRC, 'rb').read()
p = 96
ents = []
while p + 20 <= len(d):
    nm = d[p:p + 4]
    ln, o = struct.unpack('<II', d[p + 4:p + 12])
    if not all((32 <= c < 127 for c in nm)):
        break
    ents.append((nm.decode('latin1'), ln, o))
    p += 20
cast = [e for e in ents if e[0] == 'tSAC']
med = [e for e in ents if e[0] == 'DEMX']

def member_name(i):
    body = d[cast[i][2]:cast[i][2] + cast[i][1]]
    best = None
    for m in re.finditer(b'([\\x1a-\\x30])([\\x03-\\x14])([A-Za-z0-9_]+)\\x1c', body):
        L = m.group(2)[0]
        if m.group(1)[0] == 26 + L and len(m.group(3)) == L:
            best = m.group(3).decode()
    return best or '?'

def member_text(i):
    """XMED 内 id==0002 文本块按序拼接（块体 = \\x00 + hex 长度 + ',' + 文本）"""
    ln, o = (med[i][1], med[i][2])
    body = d[o:o + ln]
    out = []
    for m in re.finditer(b'\\x03' + b'0002' + b'[0-9A-F]{16}', body):
        q = m.end()
        if body[q:q + 1] != b'\x00':
            continue
        c = body.index(b',', q + 1)
        n = int(body[q + 1:c], 16)
        out.append(body[c + 1:c + 1 + n])
    return b''.join(out)
assert len(cast) == len(med) == 412, (len(cast), len(med))
lines = []
stat = dict(mes=0, mes_empty=0, title=0, opt=0, name_dropped=0, repair=0, branch_dup=0)

def emit(text, sep):
    """sep=True 表示与上一条之间隔了 .JUMP/.SCT/*label（互斥分支的另一版本）⇒ 同文只留一条"""
    if sep and lines and (lines[-1] == text):
        stat['branch_dup'] += 1
        return False
    lines.append(text)
    return True
for i in range(len(med)):
    txt = member_text(i).decode('cp932')
    sep = True
    for raw in txt.split('\r'):
        if raw.startswith('.MES '):
            m = re.match('\\.MES (\\d+)(?: (.*))?$', raw, re.S)
            if not m:
                continue
            body = m.group(2) or ''
            body = body.replace(' ', '')
            body = body.replace('｣', '」')
            if not body:
                stat['mes_empty'] += 1
                continue
            if body.startswith('【') and '】' in body:
                body = body.split('】', 1)[1]
                stat['name_dropped'] += 1
            if body == '「わー！\u3000お茶こぼれるってっ！！':
                body += '」'
                stat['repair'] += 1
            if body == '「にゃ～っ！\u3000ひたひのね～（＞＜」':
                body = '「にゃ～っ！\u3000ひたひのね～（＞＜）」'
                stat['repair'] += 1
            if not body:
                continue
            if emit(body, sep):
                stat['mes'] += 1
            sep = False
        elif raw.startswith('.TITLE '):
            m = re.match('\\.TITLE (\\d+) (.+)$', raw, re.S)
            if not m:
                continue
            t = m.group(2).replace(' ', '')
            if t.startswith('【') and t.endswith('】'):
                t = t[1:-1]
            if emit(t, sep):
                stat['title'] += 1
            sep = False
        elif raw.startswith('.SELECT '):
            m = re.match('\\.SELECT (\\d+) ?(.*)$', raw, re.S)
            if not m:
                continue
            for o in [x for x in m.group(2).split(' ') if x]:
                if emit(o, sep):
                    stat['opt'] += 1
                sep = False
        elif raw.startswith('*') or raw.startswith('.JUMP') or raw.startswith('.SCT'):
            sep = True
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
print(stat)
print('lines', len(lines), 'bytes', os.path.getsize(OUT))
