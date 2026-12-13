"""遙かなる時空の中で２ (PSP) EEM 剧本提取器
容器: KOEID0.BIN -> CDAR v2 -> het/%02d%04d
EEM: 头部 XOR 55 字节密钥(= '(C) KOEI. Copyright KOEI Co.,ltd. All rights reserved.\x00')
     表A / 正文B 各自用同一密钥从块首重新起相位解密。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, re, os, sys, io
P = 'iso/PSP_GAME/USRDIR/KOEID0.BIN'
ROWS = [l.split('\t') for l in open('names0.txt', encoding='utf-8').read().splitlines()]
_F = open(P, 'rb')
ELF = open('iso/SYSDIR/BOOT.BIN', 'rb').read()
KEY = ELF[1521536 + 84:1521536 + 84 + 55]
FONT_REMAP = {'＄': '！？', '￠': '！！', '￡': '？！'}
EXPR = set(_ptp_config.value('text_data_3251c747ce').split())
DROPTAG = re.compile('^［(音声[^］]*|目パチ始|目パチ止|ウェイト[0-9]*)］$')
VARMAP = _ptp_config.value('varmap_eed85e8a09')
PROT = '高倉花梨'
var_used = {}

def entry(i):
    idx, name, a, off, size = ROWS[i]
    off = int(off)
    size = int(size)
    _F.seek(off)
    blob = _F.read(max(size, 1))
    if blob[:1] == b'x':
        try:
            return zlib.decompress(blob)
        except Exception:
            return blob
    return blob

def dec(b):
    return bytes((b[i] ^ KEY[i % 55] for i in range(len(b))))

def eem_body(i):
    d = entry(i)
    h = dec(d[8:256])
    chkA, chkB, typ, boff, sizeA, sizeB = struct.unpack_from('<6I', h, 0)
    A = dec(d[boff:boff + sizeA])
    B = dec(d[boff + sizeA:boff + sizeA + sizeB])
    return (A, B, sum(A) & 4294967295 == chkA and sum(B) & 4294967295 == chkB)

def all_idx():
    out = []
    for i in range(0, len(ROWS)):
        nm = ROWS[i][1]
        if len(nm) == 6 and nm.isdigit():
            out.append(i)
    return sorted(out, key=lambda i: ROWS[i][1])

def clean_text(s):
    s = re.sub('［呼び名］［([^］]*)］', lambda m: PROT if m.group(1) in ('主人公',) else m.group(1), s)
    s = s.replace('［主人公姓名］', PROT).replace('［主人公名］', PROT).replace('［主人公姓］', '高倉')

    def vrep(m):
        t = m.group(1)
        if t in VARMAP:
            var_used[t] = var_used.get(t, 0) + 1
            return VARMAP[t]
        var_used[t] = var_used.get(t, 0) + 1
        return '【%s】' % t
    s = re.sub('［([^］]*)］', vrep, s)
    s = s.replace('｛', '').replace('｝', '')
    for k, v in FONT_REMAP.items():
        s = s.replace(k, v)
    return s

def is_tag_only(line):
    """整行只有 显示用标签（表情/语音/眨眼/等待）时返回 True"""
    t = line.strip()
    if not t or not t.startswith('［'):
        return False
    pos = 0
    while pos < len(t) and t[pos] == '［':
        e = t.find('］', pos)
        if e < 0:
            return False
        tag = t[pos:e + 1]
        inner = tag[1:-1]
        if not (DROPTAG.match(tag) or inner in EXPR or inner == ''):
            return False
        pos = e + 1
    return pos == len(t)

def parse(B):
    lines = B.decode('cp932', 'replace').split('\r\n')
    out = []
    seg = []
    cur_msg = None
    title = None
    pending_title = []

    def flush():
        if seg:
            txt = clean_text(''.join(seg)).strip()
            if txt and txt not in ('。',):
                out.append(txt)
        seg.clear()
    for ln in lines:
        if ln.startswith('#'):
            continue
        s = ln.strip()
        if not s:
            continue
        m = re.match('^(\\d{4})\\.(.*)$', s)
        if m:
            flush()
            cur_msg = m.group(1)
            rest = m.group(2)
            continue
        if is_tag_only(s):
            continue
        while True:
            i1 = s.find('■')
            i2 = s.find('▼')
            i3 = s.find('▽')
            cand = [(x, c) for x, c in ((i1, '■'), (i2, '▼'), (i3, '▽')) if x >= 0]
            if not cand:
                seg.append(s)
                break
            k, ch = min(cand)
            seg.append(s[:k])
            flush()
            s = s[k + 1:]
            if not s.strip():
                break
    flush()
    return out

def main():
    outp = sys.argv[1] if len(sys.argv) > 1 else 'out.txt'
    idxs = all_idx()
    print('files:', len(idxs))
    all_lines = []
    bad = []
    for i in idxs:
        try:
            A, B, ok = eem_body(i)
        except Exception as e:
            bad.append((i, str(e)))
            continue
        if not ok:
            bad.append((i, 'checksum'))
            continue
        ls = parse(B)
        all_lines.extend(ls)
    with io.open(outp, 'w', encoding='utf-8-sig', newline='\n') as f:
        for l in all_lines:
            f.write(l + '\n')
    print('lines:', len(all_lines), 'bad:', len(bad))
    print('unresolved vars:', var_used)
if __name__ == '__main__':
    main()
