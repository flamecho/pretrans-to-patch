# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Malie System (GreenWood) 通用提取工具 —— OmegaVampire repack / 断罪のマリア 实证.

能力：
  1) 从 WinRAR SFX(.exe) 切出内嵌 RAR5（可选）；
  2) 解密并列出/解包 Malie 加密归档（Camellia LIBP，自动暴力 20 组密钥）；
  3) 解析明文编译脚本 system/exec.dat → 每『一次点击』一行文本。


Public preparation: the third-party algorithm/table portions named in catalog.json are omitted; their call sites require a separately acquired compatible provider. No platform/title key database is bundled."""

def _pretrans_external(variable, symbol, *args, **kwargs):
    """Load an explicitly selected adapter; no third-party algorithm is bundled."""
    import os, importlib
    module = os.environ.get(variable)
    if not module:
        raise ImportError('Provide a separately acquired compatible adapter module in ' + variable + '; symbol: ' + symbol)
    return getattr(importlib.import_module(module), symbol)(*args, **kwargs)
import struct, sys, os, re, argparse, subprocess, tempfile
M32 = 4294967295

def camellia_decrypt128(*args, **kwargs):
    return _pretrans_external('PRETRANS_PROVIDER_836A930DF996', 'camellia_decrypt128', *args, **kwargs)

def read_decrypt(data, key_index, offset, length):
    if key_index == -1:
        return data[offset:offset + length]
    pad = offset % 16
    aligned = length + pad + 15 & ~15
    buf = bytearray(data[offset - pad:offset - pad + aligned])
    for b in range(aligned // 16):
        off = offset - pad + b * 16
        buf[b * 16:b * 16 + 16] = camellia_decrypt128(key_index, buf[b * 16:b * 16 + 16], off)
    return bytes(buf[pad:pad + length])

def detect_key(*args, **kwargs):
    return _pretrans_external('PRETRANS_PROVIDER_836A930DF996', 'detect_key', *args, **kwargs)

def read_libp(data, key):
    """解 LIBP。**块大小不固定**：PC 版 Malie 多为 1024B，PSV 版 MalieVita 为 2048B
    （exdieslib 注释也承认「Maybe this was always a bug」）。这里以「最大偏移最贴近
    文件尾」为判据自动选择 1024 / 2048（可选 4096）。"""
    hdr = read_decrypt(data, key, 0, 16)
    sig, e1, e2, _ = struct.unpack_from('<4sIII', hdr, 0)
    jbase = 16
    r1 = read_decrypt(data, key, jbase, e1 * 32)
    jbase += e1 * 32
    r2 = read_decrypt(data, key, jbase, e2 * 4)
    jbase += e2 * 4
    E2 = list(struct.unpack_from('<%dI' % e2, r2, 0))
    mx = max(E2) if E2 else 0
    base, unit = (None, None)
    best = None
    for u in (1024, 2048, 4096):
        b = jbase + u - 1 & ~(u - 1)
        d = abs(b + mx * u - len(data))
        if best is None or d < best[0]:
            best = (d, b, u)
    _, base, unit = best
    E1 = []
    for i in range(e1):
        nm = r1[i * 32:i * 32 + 20].split(b'\x00')[0].decode('cp932', 'replace')
        fl, oi, ln = struct.unpack_from('<III', r1, i * 32 + 20)
        E1.append((nm, fl, oi, ln))
    out = []

    def walk(p, st, cnt):
        for i in range(cnt):
            nm, fl, oi, ln = E1[st + i]
            full = p + '/' + nm if p else nm
            if fl & 65536:
                out.append((full, base + E2[oi] * unit, ln))
            else:
                walk(full, oi, ln)
    walk('', 0, 1)
    return (sig, out)

def parse_exec(d):
    N = len(d)
    o = 0

    def u32():
        nonlocal o
        v = struct.unpack_from('<I', d, o)[0]
        o += 4
        return v

    def getnext():
        nonlocal o
        f = u32()
        while f:
            o += 4
            f = u32()
    varc = u32()
    for _ in range(varc):
        sz = u32()
        o += sz & 2147483647
        getnext()
        o += 16
    o += 4
    fcnt = u32()
    FUNCS = []
    for _ in range(fcnt):
        sz = u32()
        nm = d[o:o + (sz & 2147483647)].decode('utf-16-le', 'replace').rstrip('\x00')
        o += sz & 2147483647
        fid = u32()
        res = u32()
        coff = u32()
        FUNCS.append((nm, fid, coff))
    lcnt = u32()
    for _ in range(lcnt):
        sz = u32()
        o += (sz & 2147483647) + 4
    dsz = u32()
    VM_DATA = d[o:o + dsz]
    o += dsz
    csz = u32()
    VM_CODE = d[o:o + csz]
    o += csz
    unk = u32()
    assert unk * 8 <= N - o
    cnt = unk
    vIdx = [struct.unpack_from('<II', d, o + i * 8) for i in range(cnt)]
    o += cnt * 8
    stsz = u32()
    STRT = d[o:o + stsz]
    return {'FUNCS': FUNCS, 'VM_DATA': VM_DATA, 'VM_CODE': VM_CODE, 'vIdx': vIdx, 'STRT': STRT}
SKIP_AFTER = {1: 4, 2: 1, 3: 2, 4: 1, 5: 2, 6: 2}

def walk_script(P, name_default='マリア'):
    FUNCS, VM_DATA, VM_CODE, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
    NAME2ID = {n: i for n, i, c in FUNCS}
    NAME2OFF = {n: c for n, i, c in FUNCS}

    def gs(i):
        off, ln = vIdx[i]
        return STRT[off:off + ln].decode('utf-16-le', 'replace')

    def vs(off):
        e = VM_DATA.find(b'\x00\x00', off)
        if e < 0:
            e = min(len(VM_DATA), off + 4096)
        return VM_DATA[off:e].decode('utf-16-le', 'replace')
    MSG = NAME2ID['_ms_message']
    NM = NAME2ID['MALIE_NAME']
    TAG = NAME2ID['tag']
    ST = []
    pc = NAME2OFF['maliescenario']
    last = None
    out = []
    while pc < len(VM_CODE):
        op = VM_CODE[pc]
        if op == 51:
            break
        i = pc + 1
        sz = 1
        par = None
        push = None
        if op <= 2:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
        elif op == 3:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 6
        elif op == 4:
            par = VM_CODE[i]
            sz = 3
        elif op == 7:
            if ST:
                ST.pop()
        elif op in (8, 13):
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = par | 2147483648
        elif op == 9:
            par = VM_CODE[i]
            sz = 2
            last = par
            push = par
        elif op == 10:
            par = struct.unpack_from('<H', VM_CODE, i)[0]
            sz = 3
            last = par
            push = par
        elif op == 12:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            last = par
            push = par
        elif op == 14:
            if ST:
                ST.pop()
        elif op == 15:
            push = 2147483648
        elif op == 17:
            par = VM_CODE[i]
            sz = 2
            push = par | 2147483648
        elif op in (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40):
            if ST:
                ST.pop()
        elif op == 45:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = 2147483648
        elif op == 49:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
        elif op == 50:
            par = VM_CODE[i]
            sz = 2
        if push is not None:
            ST.append(push)
        if op in (45, 4, 3):
            if par == MSG:
                if ST:
                    ST.pop()
                idx = (ST[-1] if ST else 0) & 2147483647
                ST.clear()
                ST.append(0)
                out.append(gs(idx))
            elif par == NM or par == TAG:
                pass
        pc += sz
    return (out, gs)

def decode_boxes(s, name_default='マリア'):
    """一条 _ms_message 字符串 → 若干「文本框」文本。

    ⚠️ 关键：字符串内部用 `0x0007 0x0006` 分隔**文本框（= 一次玩家点击）**，
    必须切分成多行；`0x000A` 才是框内软换行（合并）。其余：
      `07 08 <语音名> 00` = LoadVoice 开始、`07 09` = 结束、
      `07 01 <本体> 0A <読み> 00` = 注音（只保留本体）、`07 04` = 句内停顿（丢）、
      `07 0C <id> 00` = 主人公名宏、`00` 单独出现 = 语音名终止 / 段分隔。
    旧版把 07/06 当「句尾」直接删，会把同一 `_ms_message` 里的多个文本框并成一行。
    """
    out = []
    for seg in s.split('\x07\x06'):
        o = []
        i = 0
        n = len(seg)
        while i < n:
            c = ord(seg[i])
            if c == 7 and i + 1 < n:
                sub = ord(seg[i + 1])
                i += 2
                if sub == 12:
                    o.append(name_default)
                elif sub == 1:
                    j = seg.find('\x00', i)
                    j = n if j < 0 else j
                    o.append(seg[i:j].split('\n')[0])
                    i = j + 1 if j < n else n
                elif sub in (7, 8):
                    j = seg.find('\x00', i)
                    i = n if j < 0 else j + 1
                continue
            if c == 0 or c == 10:
                i += 1
                continue
            if 1 <= c <= 6:
                i += 1 + SKIP_AFTER.get(c, 0)
                continue
            o.append(seg[i])
            i += 1
        t = ''.join(o).strip()
        if t:
            out.append(t)
    return out

def decode_text(s, name_default='マリア'):
    """兼容旧调用：返回整条串合并后的文本（多框以 \\n 连接）。"""
    return '\n'.join(decode_boxes(s, name_default))

def main():
    ap = argparse.ArgumentParser(description='Malie System extractor')
    ap.add_argument('input', help='.dat / exec.dat / SFX .exe')
    ap.add_argument('--list', action='store_true', help='list LIBP contents')
    ap.add_argument('--extract', metavar='OUTDIR', help='extract LIBP contents')
    ap.add_argument('--text', action='store_true', help='parse exec.dat -> txt (stdout)')
    ap.add_argument('--name', default='マリア', help='protagonist default name for 0x07 0x0C macro')
    a = ap.parse_args()
    d = open(a.input, 'rb').read()
    if a.text:
        P = parse_exec(d)
        msgs, _ = walk_script(P, a.name)
        for s in msgs:
            for t in decode_boxes(s, a.name):
                print(t)
        return
    k = detect_key(d[:64])
    if k is None:
        print('no Camellia key matched (not a Malie LIBP archive?)')
        return
    sig, entries = read_libp(d, k)
    print('# key index = %d, sig=%s, files=%d' % (k, sig, len(entries)))
    if a.list or not a.extract:
        for f, o, l in entries:
            print('%10d  %s' % (l, f))
    if a.extract:
        os.makedirs(a.extract, exist_ok=True)
        for f, o, l in entries:
            data = read_decrypt(d, k, o, l)
            p = os.path.join(a.extract, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(data)
        print('# extracted %d files -> %s' % (len(entries), a.extract))
if __name__ == '__main__':
    main()
