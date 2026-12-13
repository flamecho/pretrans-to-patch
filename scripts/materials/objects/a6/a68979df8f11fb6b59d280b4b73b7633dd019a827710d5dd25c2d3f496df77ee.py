# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
金色のコルダ (PSP) 剧本/文本提取器  (自包含, 无外部依赖)
================================================================
解码 : 汉字 = cp932 双字节;
       假名/标点 = 单字节半角片假名 0xA1-0xDF (实际渲染为平假名)
文本段 : `20 <len>` 或 `25 <len>` + len 字节 (自定界)
码流 :
   5d 00 00           行内换行
   5d 01/02/03 00     文本框结束 -> 一次点击结束
   5d 04 00           文本框开始
   5d 05/08/14/17/11/2d 00   文本框设置
   5d <field> 00  [5b <entity:u16> 00]   插入「实体 <entity> 的 <field> 字段」

运行期插入模型 (实测):
   `5d <field> 00` 后紧随 `5b <entity> 00` (= 后缀式操作数);
   实体 0x400-0x7E2 = NPC, 其 姓/名 见 RUNTIME.DAT 对照表;
   实体 0x2E-0x38    = 主要角色 (ID↔角色 尚未定位);
   字段 0x0d=姓, 0x1a=名, 0x2a=場所, 0x2c/0x1d/0x0c=数, 0x1c/0x1e=スキル,
        0x22/0x23=アイテム, 0x09=用語マーカー(无内容), 其余=用語
   无法确定值者输出语义标签 〔人物〕/〔場所〕/〔数〕/〔スキル〕/〔アイテム〕/〔用語〕
   单字节 0xA0 = 零宽标记 -> 删除
字体替换槽 (cp932 西里尔/希腊位) -> 按键/记号 映射

输出 : 一次点击(一个文本框) = 一行; 行内换行合并; UTF-8-BOM + 纯 LF
用法 : python corda_psp_extract.py <event_dir> <out.txt> [--npc npc_table.json] [--gloss] [<单文件.dat>]
"""
import os, sys, glob, re, json, unicodedata

def _build_hw():
    m = {161: '。', 162: '「', 163: '」', 164: '、', 165: '・', 176: 'ー'}
    for b in range(166, 222):
        fw = unicodedata.normalize('NFKC', bytes([b]).decode('cp932'))
        m[b] = chr(ord(fw) - 96) if len(fw) == 1 and 12449 <= ord(fw) <= 12534 else fw
    m[222] = '゙'
    m[223] = '゚'
    return m
HW = _build_hw()
ICON_PAIR = {'ЩЪ': '〔ＳＴＡＲＴ〕', 'ЫЬ': '〔ＳＥＬＥＣＴ〕'}
ICON = {'И': '○', 'Й': '×', 'К': '△', 'Л': '□', 'М': '〔アナログパッド〕', 'О': '〔方向キー〕', 'П': '〔左右〕', 'Р': '〔上下〕', 'С': 'Ｒ', 'Т': 'Ｌ', 'α': '！', 'β': '？', 'γ': '♥', 'ε': '™'}
OP2 = {93, 91, 35, 70, 69}
OP3 = {126}
OP1 = (set(range(0, 64)) | {64, 92, 127}) - OP2 - OP3
LINE_END = {0}
BOX_END = {1, 2, 3}
BOX_BEGIN = {4}
BOX_SETUP = {5, 8, 20, 23, 17, 45}
FIELD_NAME = {13: 0, 26: 1}
MAIN_CHAR = {46: ('日野', '香穂子'), 47: ('月森', '蓮'), 48: ('土浦', '梁太郎'), 49: ('志水', '桂一'), 50: ('火原', '和樹'), 51: ('柚木', '梓馬'), 52: ('冬海', '笙子'), 53: ('天羽', '菜美'), 54: ('金澤', '紘人'), 55: ('王崎', '信武'), 56: ('リリ', 'リリ')}
FIELD_LABEL = {14: '〔人物〕', 32: '〔作曲者〕', 42: '〔場所〕', 44: '〔数〕', 29: '〔数〕', 12: '〔数〕', 28: '〔スキル〕', 30: '〔スキル〕', 34: '〔アイテム〕', 35: '〔アイテム〕', 31: '〔用語〕', 37: '〔用語〕', 41: '〔用語〕', 10: '〔用語〕', 11: '〔用語〕', 27: '〔用語〕', 40: '〔用語〕', 36: '〔用語〕'}
DROP_INS = {9}
INSERT = set(FIELD_NAME) | set(FIELD_LABEL) | DROP_INS

def look_name(entity, idx, npc):
    """实体 -> (姓/名)[idx]; 未知返回 None"""
    if entity is None:
        return None
    e = MAIN_CHAR.get(entity)
    if e:
        return e[idx]
    r = npc.get(str(entity))
    if r:
        return r[idx]
    return None

def is_text(b):
    return 64 <= b <= 126 or 128 <= b <= 252

def walk(data):
    """-> list of (kind, value, offset)"""
    ev, i, n = ([], 0, len(data))
    while i < n:
        b = data[i]
        if b in (32, 37):
            ln = data[i + 1]
            seg = data[i + 2:i + 2 + ln]
            if len(seg) == ln and ln > 0 and all((is_text(x) for x in seg)):
                ev.append(('TXT', seg, i))
                i += 2 + ln
                continue
        if b == 93 and i + 2 < n and (data[i + 2] == 0):
            ev.append(('TERM', data[i + 1], i))
            i += 3
            continue
        if b == 91 and i + 2 < n and (data[i + 2] == 0):
            ev.append(('SET', data[i + 1], i))
            i += 3
            continue
        if b in OP2:
            i += 3
            continue
        if b in OP3:
            i += 4
            continue
        if b in OP1:
            i += 2
            continue
        i += 1
    return ev

def decode(seg):
    out, i = ([], 0)
    while i < len(seg):
        c = seg[i]
        if 129 <= c <= 159 or 224 <= c <= 252:
            out.append(seg[i:i + 2].decode('cp932', errors='replace'))
            i += 2
        elif c == 160:
            while i < len(seg) and seg[i] == 160:
                i += 1
            if i < len(seg) and seg[i] == 161:
                i += 1
            out.append('…')
        elif c in HW:
            out.append(HW[c])
            i += 1
        elif 32 <= c < 127:
            out.append(chr(c))
            i += 1
        else:
            i += 1
    return ''.join(out)

def apply_icons(s):
    for k, v in ICON_PAIR.items():
        s = s.replace(k, v)
    return ''.join((ICON.get(ch, ch) for ch in s))
_READ = '[ぁ-んァ-ヾ゛゜ー・\\u2010\\u2015\\uff0d\\u301c\\uff5e\\u3099\\u309a \u3000]'
GLOSS = re.compile('^(.{1,10}?)（(' + _READ + '+)）(.*)$')
READ_INLINE = re.compile('(?<=[^\\s（、。！？「」『』])（' + _READ + '+）')

def to_gloss(s):
    m = GLOSS.match(s)
    if m:
        return '【%s】%s' % (m.group(1), READ_INLINE.sub('', m.group(3)))
    return READ_INLINE.sub('', s)

def parse_boxes(data, npc=None, gloss=False):
    boxes, lines, line = ([], [], [])
    npc = npc or {}
    ev = walk(data)

    def end_line():
        nonlocal line
        if line:
            lines.append(''.join(line))
            line = []

    def end_box():
        nonlocal lines
        end_line()
        if lines:
            joined = ''.join(lines)
            if len(lines) >= 8 and (not GLOSS.match(joined)):
                for ln in lines:
                    t = apply_icons(ln)
                    if t.strip('。.… \u3000\u3000'):
                        boxes.append(to_gloss(t) if gloss else t)
            else:
                t = apply_icons(joined)
                if t.strip('。.… \u3000\u3000'):
                    boxes.append(to_gloss(t) if gloss else t)
        lines = []
    for k, (kind, val, off) in enumerate(ev):
        if kind == 'TXT':
            line.append(decode(val))
        elif kind == 'TERM':
            if val in LINE_END:
                end_line()
            elif val in BOX_END:
                end_box()
            elif val in BOX_BEGIN:
                end_box()
            elif val in FIELD_NAME:
                ent = ev[k + 1][1] if k + 1 < len(ev) and ev[k + 1][0] == 'SET' else None
                nm = look_name(ent, FIELD_NAME[val], npc)
                line.append(nm if nm else '〔人物〕')
            elif val in FIELD_LABEL:
                line.append(FIELD_LABEL[val])
            else:
                pass
    end_box()
    return boxes

def main():
    argv = sys.argv[1:]
    gloss = '--gloss' in argv
    npc = {}
    if '--npc' in argv:
        i = argv.index('--npc')
        npc = json.load(open(argv[i + 1], encoding='utf-8'))
        del argv[i:i + 2]
    skip = set()
    if '--skip' in argv:
        i = argv.index('--skip')
        skip = set(argv[i + 1].split(','))
        del argv[i:i + 2]
    argv = [a for a in argv if not a.startswith('--')]
    src, outp = (argv[0], argv[1])
    only = argv[2] if len(argv) > 2 else None
    files = [os.path.join(src, only)] if only else sorted(glob.glob(os.path.join(src, '*.DAT')))
    files = [p for p in files if os.path.basename(p) not in skip]
    out, n = ([], 0)
    for p in files:
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            continue
        for t in parse_boxes(open(p, 'rb').read(), npc=npc, gloss=gloss):
            out.append(t)
            n += 1
    with open(outp, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print(f'{len(files)} files, {n} lines -> {outp}')
if __name__ == '__main__':
    main()
