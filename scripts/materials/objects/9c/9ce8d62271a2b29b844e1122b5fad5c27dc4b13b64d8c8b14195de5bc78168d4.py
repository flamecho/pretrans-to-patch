# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
KoiGIG ～DEVIL×ANGEL～ (TWOFIVE / DonMaccow, 2007) 文本提取器
引擎: MNP (GameRes.Formats.Mnp)  — 归档 ARC!/MMA，加密+自定义 LZ
剧本: data34.mma 内 sn_* (MNP 脚本，cp932)
UI/系统: data35.mma 内 *_mode / SystemInfo
规范: 一次点击 = 一行；行内换行合并；保留日文；不加说话人前缀；主角名 inline
"""
import os, re, sys, struct
KEY = bytes([119, 44, 111, 122, 113, 79, 37, 116, 108, 40, 122, 129, 76, 49, 129, 91, 119, 129, 77, 121, 41, 105, 69, 107, 121, 122, 104, 45, 105, 102, 41, 57])

def _rotl(x, n):
    return (x << n | x >> 8 - n) & 255

def _rotr(x, n):
    return (x >> n | x << 8 - n) & 255
_TAB_ROR3 = bytes((_rotr(i, 3) for i in range(256)))
_TAB_ROL5 = bytes((_rotl(i, 5) for i in range(256)))

def _xor_key(block):
    k = len(KEY)
    key = (KEY * (len(block) // k + 1))[:len(block)]
    return (int.from_bytes(block, 'big') ^ int.from_bytes(key, 'big')).to_bytes(len(block), 'big')

def decrypt(block):
    return _xor_key(block).translate(_TAB_ROR3)

def unpack_lz(data, out_size):
    e = bytearray(_xor_key(data))
    if e[0] == 192:
        src = e
        p = 1
    elif data[0] == 192:
        src = bytearray(data)
        p = 1
    elif data[0] == 0:
        return bytes(data[:out_size])
    else:
        raise ValueError('bad LZ id 0x%02x' % data[0])
    out = bytearray()
    ctl = 0
    mask = 0
    pos = p
    while len(out) < out_size:
        if mask == 0:
            if pos >= len(src):
                break
            ctl = src[pos]
            pos += 1
            mask = 128
        if ctl & mask:
            off = src[pos] << 8 | src[pos + 1]
            pos += 2
            count = (off & 31) + 3
            off = (off >> 5) + 1
            st = len(out) - off
            if count <= off:
                out += out[st:st + count]
            else:
                for _ in range(count):
                    out.append(out[st])
                    st += 1
        else:
            out.append(_TAB_ROL5[src[pos]])
            pos += 1
        mask >>= 1
    return bytes(out)

def parse_arc(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'ARC!', path
    idx = struct.unpack('<I', d[4:8])[0]
    cnt = struct.unpack('<I', d[16:20])[0]
    ents = []
    for i in range(cnt):
        o = idx + i * 20
        off, us, cs, hdr, fl = struct.unpack('<5I', d[o:o + 20])
        ents.append(dict(off=off, us=us, cs=cs, hdr=hdr, flags=fl))
    return (d, ents)

def unpack_entry(d, e):
    fl = e['flags'] & 6
    raw = d[e['off']:e['off'] + e['cs']]
    if fl == 6 and e['hdr'] == 0:
        return unpack_lz(raw, e['us'])
    elif fl == 4:
        return decrypt(d[e['off'] + e['hdr']:e['off'] + e['hdr'] + e['us']])
    return raw

def archive_names(d, ents):
    if ents and ents[0]['flags'] == 47:
        return unpack_entry(d, ents[0]).decode('cp932').replace('\r\n', '\n').split('\n')
    return []
NAME_MAP = {'name1': '柊木', 'name2': '法子', 'name3': 'ノリ', 'name4': 'シュウ・ミック・ノリ', 'name5': '賢さん・法子'}

def clean(s):
    s = re.sub('\\\\v\\([^)]*\\)', '', s)
    s = re.sub('\\\\c\\([^)]*\\)', '', s)
    s = re.sub('\\\\np\\([^)]*\\)', '', s)
    s = re.sub('\\\\nowait', '', s)
    s = re.sub('\\\\w', '', s)
    s = re.sub('\\\\var\\(([^)]*)\\)', lambda m: NAME_MAP.get(m.group(1), m.group(1)), s)
    s = s.replace('\\n', '')
    return s.strip(' \u3000')

def quoted(rest):
    i = rest.find('"')
    if i < 0:
        return None
    j = rest.rfind('"')
    if j <= i:
        return None
    return rest[i + 1:j]
TEXT_CMDS = ('put', 'item', 'site', 'nameinput')

def scan_text(decoded, out):
    """线性扫描剧本文本，put/item/site/nameinput 各输出一行；支持 'lb_xx:cmd' 行首标签"""
    for line in decoded.replace('\r\n', '\n').split('\n'):
        if not line:
            continue
        head, _, rest = line.partition('\t')
        cmd = head.rsplit(':', 1)[-1]
        if cmd in TEXT_CMDS:
            t = quoted(rest if rest else line[len(head):])
            if t is not None:
                t = clean(t)
                if t:
                    out.append(t)

def main(src, dst):
    d, ents = parse_arc(os.path.join(src, 'data34.mma'))
    names = archive_names(d, ents)
    files = {}
    for i, e in enumerate(ents):
        nm = names[i] if i < len(names) and names[i] else 'sn_%04d' % i
        files[nm] = unpack_entry(d, e)

    def block(prefix, idxs, withbad=True):
        res = []
        for n in idxs:
            res.append(n)
            b = n + 'bad'
            if withbad and b in files:
                res.append(b)
        return res
    order = []
    order.append(('■ 共通ルート', ['sn_00', 'sn_01', 'sn_01bad', 'sn_02', 'sn_03', 'sn_03bad', 'sn_04', 'sn_05', 'sn_11', 'sn_12', 'sn_21', 'sn_22']))
    order.append(('■ シュウ編', block('shu', ['sn_shu_%02d' % i for i in range(1, 20)])))
    order.append(('■ トラ編', block('tra', ['sn_tra_%02d' % i for i in range(1, 21)])))
    order.append(('■ ラン編', block('run', ['sn_run_%02d' % i for i in range(1, 19)])))
    order.append(('■ ミック編', block('mic', ['sn_mic_%02d' % i for i in range(1, 20)])))
    order.append(('■ おまけシナリオ', ['sn_99']))
    lines = []
    stats = []
    for title, fl in order:
        if lines:
            lines.append('')
        lines.append(title)
        cnt0 = len(lines)
        for fn in fl:
            if fn not in files:
                print('  [warn] missing', fn)
                continue
            tmp = []
            scan_text(files[fn].decode('cp932', 'replace'), tmp)
            lines.extend(tmp)
            stats.append((fn, len(tmp)))
        print('%-16s lines=%d' % (title, len(lines) - cnt0))
    d35, e35 = parse_arc(os.path.join(src, 'data35.mma'))
    n35 = archive_names(d35, e35)
    f35 = {}
    for i, e in enumerate(e35):
        nm = n35[i] if i < len(n35) and n35[i] else 'f_%04d' % i
        f35[nm] = unpack_entry(d35, e).decode('cp932', 'replace')
    sys_msgs = []
    sys_names = []
    si = f35.get('SystemInfo', '')
    for m in re.finditer('^item:(\\d+)=(.*)$', si, re.M):
        v = m.group(2).strip().replace('★', '')
        if v:
            sys_names.append(v)
    for fn in ['saveload_mode', 'game_mode']:
        for m in re.finditer('^(?:QuerySaveMessage|QueryLoadMessage|SaveMenuAlarmMessage)=(.*)$', f35.get(fn, ''), re.M):
            v = m.group(1).strip()
            if v:
                sys_msgs.append(v)
    out = list(lines)
    out.append('')
    out.append('■ システム／UI テキスト')
    out.append('［メッセージ］')
    out.extend(sys_msgs)
    out.append('［名札（ネームプレート）］')
    out.extend(sys_names)
    text = '\n'.join(out).rstrip('\n') + '\n'
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write(text)
    print('TOTAL lines =', len(out))
    return stats
if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else __import__('os').environ.get('PRETRANS_PATH_1F5079344BD9', 'work')
    dst = sys.argv[2] if len(sys.argv) > 2 else __import__('os').environ.get('PRETRANS_PATH_79103687BD47', 'input/out.txt')
    main(src, dst)
