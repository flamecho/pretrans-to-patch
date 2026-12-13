# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[JP]Paradise 結-MUSUBI- (PS2 / D3P Daisy2 / DDP3) 全文本提取。
复用 sgs_kai_ddp.py（同族 三国恋戦記 魁 / ディストピアの王 的容器/LZSS/密钥）。
文本命令：03 0d 36 ff 01 80 <UTF-16LE> 00 00 = STORY MESSAGE（一次点击＝一框）
          03 0d 32 ff 02 0d 0c ff 01 80 <UTF-16LE> 00 00 = CHOICE
          03 0d 37 ff / 03 0d 35 ff = 精灵/背景资源名（非文本）
"""
import sys, os, re, struct, collections
sys.path.insert(0, __import__('os').environ.get('PRETRANS_PATH_8F16140D7E2B', 'input/tools'))
import sgs_kai_ddp as K
MSG = b'\x03\r6\xff\x01\x80'
CHOICE = b'\x03\r2\xff\x02\r\x0c\xff\x01\x80'
SEP = '\\n'
RUBY = re.compile('\\|([^<>|]+)<[^<>]*>')

def read_utf16z(data, p):
    buf = bytearray()
    q = p
    while q + 1 < len(data) and (not (data[q] == 0 and data[q + 1] == 0)):
        buf += data[q:q + 2]
        q += 2
    return (buf.decode('utf-16le', 'replace'), q + 2)

def split_name(s):
    """名字独立名札窗：首段（首个 \\n 前）是名字，其后为正文。"""
    if SEP not in s:
        return ('', s)
    first, rest = s.split(SEP, 1)
    if first == '':
        return ('', rest)
    if first[:1] in '「（『':
        return ('', s)
    if set(first) <= set('？?…・'):
        return (first, rest)
    if len(first) <= 12 and rest[:1] in '「（『' and (first[-1:] not in '、。！？…'):
        return (first, rest)
    return ('', s)

def clean_msg(s):
    s = s.replace('老', '')
    s = RUBY.sub('\\1', s)
    name, s = split_name(s)
    s = re.sub('\\\\s\\[[^\\]]*\\]', '', s)
    s = re.sub('\\\\[a-zA-Z]{1,3}\\[[^\\]]*\\]', '', s)
    s = s.replace(SEP, '')
    s = s.replace('\u3000', ' ').strip()
    return s

def order_key(name):
    m = re.match('^main_sec(\\d+)$', name)
    if m:
        return (0, 0, int(m.group(1)), name)
    m = re.match('^rt_(.+?)_ch(\\d+)_sec(\\d+)([a-z]?)$', name)
    if m:
        return (1, m.group(1), int(m.group(2)) * 1000 + int(m.group(3)), name)
    m = re.match('^rt_(.+?)_chend_(\\w+)$', name)
    if m:
        return (1, m.group(1), 999999, name)
    if name == 'subroutine':
        return (9, 0, 0, name)
    return (5, 0, 0, name)

def extract_file(path, lines, stat):
    d, entries, typ = K.parse_ddp(path)
    if typ == 'DDP3':
        src = [(e[0], e[1], e[2], e[3]) for e in entries if e[0] and e[2] is not None]
        src.sort(key=lambda e: order_key(e[0]))
    elif typ == 'DDP2':
        cnt, doff = struct.unpack_from('<II', d, 4)
        src = []
        for i in range(cnt):
            off, full, stored, _ = struct.unpack_from('<IIII', d, 32 + i * 16)
            src.append((None, off, full, stored))
    else:
        raise SystemExit('unknown type %s' % typ)
    for nm, off, osz, st in src:
        try:
            plain, _ = K.get_block(d, off, osz, st)
        except Exception as e:
            print('  skip block', nm, 'err', e)
            continue
        events = []
        for m in re.finditer(re.escape(MSG), plain):
            events.append((m.start(), 'msg'))
        for m in re.finditer(re.escape(CHOICE), plain):
            events.append((m.start(), 'choice'))
        events.sort()
        for start, kind in events:
            plen = len(MSG) if kind == 'msg' else len(CHOICE)
            s, _ = read_utf16z(plain, start + plen)
            c = clean_msg(s)
            if not c:
                continue
            lines.append(c)
            stat[kind] += 1

def main():
    files = sys.argv[1:] or [__import__('os').environ.get('PRETRANS_PATH_4E1D77348710', 'input/pfm_text.dat'), __import__('os').environ.get('PRETRANS_PATH_C398F2A7D9EA', 'input/pfm_sysd.dat')]
    out = __import__('os').environ.get('PRETRANS_PATH_8E0E21018045', 'input/[JP]Paradise 結-MUSUBI-.txt')
    lines, stat = ([], collections.Counter())
    for f in files:
        if not os.path.exists(f):
            print('skip missing', f)
            continue
        print('==', f, '==')
        extract_file(f, lines, stat)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('story lines: %d   choices: %d   total: %d' % (stat['msg'], stat['choice'], len(lines)))
    print('bytes:', os.path.getsize(out))
    for t in lines[:8]:
        print('  |', t[:70])
    print('  ...')
    for t in lines[-5:]:
        print('  |', t[:70])
if __name__ == '__main__':
    main()
