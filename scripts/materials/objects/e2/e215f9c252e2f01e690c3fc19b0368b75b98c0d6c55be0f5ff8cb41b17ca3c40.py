"""維新恋華 龍馬外伝 (PSP, Vridge) 本文抽出 —— 定稿

容器 USRDIR/DATA/sc.cpk (CRI CPK v1, 361 条目)
条目结构:
  0x00  u32 记录数(部分条目为 0)
  0x100 u32 × n 记录偏移表（相对条目起点，递增）
  记录   FFF0 [说话人类型码][名字码…] FFFF [正文码…] FFFE(框内换行/合并) FFFB [参数块] [FFF7 '？' FFFC 选项…]
  选项   FFFF <正文> FFFF 0000 <跳转号> … 以 FFFF 0000 0000 收尾
字符码 = 「有效 SJIS 双字节字符按码位排序的序号」
  code ≤ 0x00CF -> 索引 code ; 0x00D0..0x01E9 -> code+1 ; ≥0x01EA -> code+0x74
FF4D <読み索引> <被注釈語> FF4C = ルビ（読み丢弃，被注釈語保留）
FFE7 = 姓(佐和) / FFE6 = 名(菜乃香)   ← 与 花柳剣士伝 相反，由 {FFE7}{FFE6}=全名 与「{FFE6}さん」定序
私有槽（表索引 0x0DF4 起）逐字以文内搭配定值，见 LV2；未定值槽保留 None
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
import re
import struct
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import cpk_v1
CPK = os.path.join(ROOT, _ptp_config.value('input_ac2d9ad105'), 'PSP_GAME', 'USRDIR', 'DATA', 'sc.cpk')
OUT = os.path.join(ROOT, '提取结果', '[PSP-JP]維新恋華 龍馬外伝.txt')
NAME_SEI, NAME_MEI = ('佐和', '菜乃香')
SKIP_ENTRY = {295}
TRAIL = list(range(64, 127)) + list(range(128, 253))

def build_codes():
    L = []
    for lead in list(range(129, 160)) + list(range(224, 252)):
        for tr in TRAIL:
            try:
                ch = bytes([lead, tr]).decode('cp932')
            except Exception:
                continue
            if len(ch) == 1:
                L.append(ch)
    return L
CODES = build_codes()
LV2 = _ptp_config.value('lv2_e0d21bd8d2')
NOCHAR = '〔未解析〕'
SEPS = set('，；：！？゛゜´｀¨＾￣＿ヽヾゝゞ〇ー―．、。・／＼｜’‘“”☆★※‥')

def decode(code):
    if code == 0:
        return ''
    if code in LV2:
        return LV2[code] if LV2[code] else NOCHAR
    i = code if code <= 207 else code + 1 if code <= 489 else code + 116
    return CODES[i] if 0 <= i < len(CODES) else None
KEEP = {65534, 65510, 65511, 65357, 65356}

def table_offsets(b):
    n = len(b) // 4
    tab = []
    for i in range(n):
        if 256 + 4 * i + 4 > len(b):
            break
        v = struct.unpack_from('<I', b, 256 + 4 * i)[0]
        if v == 0 or v >= len(b):
            break
        if tab and v <= tab[-1]:
            break
        tab.append(v)
    return tab

def is_text_char(c):
    if c in 'ゝゞ・ーヽヾ':
        return False
    return 'ぁ' <= c <= 'ヿ' or '一' <= c <= '鿿' or c in '「『'

def decode_seq(codes):
    """码列表 -> 字符串（ルビ FF4D 丢読み、FFE6/FFE7 换名）"""
    out = []
    i = 0
    while i < len(codes):
        x = codes[i]
        if x == 65534:
            i += 1
            continue
        if x == 65357:
            i += 2
            continue
        if x == 65356:
            i += 1
            continue
        if x == 65511:
            out.append(NAME_SEI)
            i += 1
            continue
        if x == 65510:
            out.append(NAME_MEI)
            i += 1
            continue
        if x >= 61440:
            i += 1
            continue
        ch = decode(x)
        out.append(ch if ch is not None else NOCHAR)
        i += 1
    return ''.join(out)

def record_text(seg):
    """seg = 一条记录的 u16 列表（从 FFF0 起）"""
    if not seg or seg[0] != 65520 or 65535 not in seg:
        return ('', [])
    j = seg.index(65535)
    body = []
    i = j + 1
    while i < len(seg):
        x = seg[i]
        if x >= 61440 and x not in KEEP:
            break
        body.append(x)
        i += 1
    tail = seg[i:]
    s = decode_seq(body)
    opts = []
    if 65527 in tail and 65532 in tail:
        t = tail[tail.index(65532) + 1:]
        fields = []
        cur = []
        for x in t:
            if x == 65535:
                fields.append(cur)
                cur = []
            else:
                cur.append(x)
        fields.append(cur)
        for fld in fields:
            while fld and fld[0] == 0:
                fld.pop(0)
            while len(fld) > 1:
                head = decode(fld[0]) or ''
                if len(head) == 1 and (not is_text_char(head) or head in '仝〆∥々'):
                    fld.pop(0)
                else:
                    break
            if fld:
                opts.append(fld)
    os_ = []
    for o in opts:
        s2 = decode_seq(o).strip()
        if not s2 or NOCHAR in s2 or '￣' in s2:
            continue
        kana = sum((1 for c in s2 if 'ぁ' <= c <= 'ヿ'))
        if not (s2.startswith('「') and s2.endswith('」')) and kana < 2:
            continue
        if any((not ('ぁ' <= c <= 'ヿ' or '一' <= c <= '鿿' or c in '「」『』、。…‥ー・！？\u3000〜～') for c in s2)):
            continue
        os_.append(s2)
    return (s.strip(), os_)

def main():
    c = cpk_v1.CPK(CPK)
    f = open(CPK, 'rb')
    lines = []
    for e in sorted(c.entries, key=lambda x: x['id']):
        if e['id'] in SKIP_ENTRY:
            continue
        f.seek(e['offset'])
        b = f.read(e['FileSize'])
        n = len(b) // 2
        v = struct.unpack_from('<%dH' % n, b, 0)
        tab = []
        if tab:
            spans = []
        else:
            st = [i * 2 for i, x in enumerate(v) if x == 65520]
            spans = [(a, st[k + 1] if k + 1 < len(st) else len(b)) for k, a in enumerate(st)]
        for a, z in spans:
            seg = list(struct.unpack_from('<%dH' % ((z - a) // 2), b, a))
            t, opts = record_text(seg)
            if t:
                lines.append(t)
            for o in opts:
                lines.append(o)
    cut = [i for i, s in enumerate(lines) if s.startswith('【キャスト】')]
    if cut:
        lines = lines[:cut[0]]
    lines = [s.replace('[0000]', '').strip() for s in lines]
    lines = [s for s in lines if s]
    print('lines', len(lines))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as g:
        g.write('\n'.join(lines) + '\n')
    print('->', OUT)
if __name__ == '__main__':
    main()
