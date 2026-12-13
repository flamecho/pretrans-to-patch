# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""桜蘭高校ホスト部 (PS2-JP, SLPM-667.38 / Otomate·Idea Factory 2006) 剧本文本提取

容器链路
  ISO9660 -> UNION/SCRIPT.UNI                    [CRI UNI2]
    "UNI2" + u32(0x10000) + u32 nfiles(118) + u32 1 + u32 2
    FAT : 0x800 起 16B/条 = [FileID][startCluster][sizeClusters][sizeBytes]
          绝对偏移 = 0x1000 + startCluster*0x800   (0x1000 起为数据区)
    子文件 : "STCM2 File Make By Minku 07.0" 起；"CODE_START_\\0" 后 24 字节 = 代码段
  代码段 = op 链 [u32 size][payload(size-4)]
    文本 op: payload = [u32 addr][ff000000][ff000000][0][L/4][1][L][cp932 text(L 含 4B 对齐填充)]
                       [0][cmd][flag]      (28 + L + 12 == len(payload))
    cmd(显示类)：
      0xd2       同一文本框内软换行（不点击）——实测 96% 段末落在词中，且名札亦用此码
      0xd3       框末（一次点击）
      0x34 0x35 0xdc 0xdd   框末变体（同样一次点击，语义差异不影响行界）
      0xe7 0xe6  选项：0xe7 为「问句末段 + 前 N-1 条选项」，0xe6 为最后一条选项
    非显示类（不收）：0x33/0x66/0x5/0x7a/0x96/0x98/0xa9/0x82/0x13/0x3d/0x6e… 资源名・
                     变量名・名札表・章题常量

成行
  一次点击 = 一行：0xd2 合并，其余显示码 flush。
  名札：短串（无句读/引号，<=10 字）且**下一记录以「（『 开头** ⇒ 独立名字窗，丢该行、不加前缀。
  资源名（纯 ASCII）与空占位丢弃。
"""
import struct
import os
import re
import sys
import json
import collections
HOME = os.environ.get('VNTRANS_HOME', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.environ.get('OURAN_SRC', os.path.join(HOME, __import__('os').environ.get('PRETRANS_PATH_A598BB9E1D8B', 'work'), 'iso', 'UNION', 'SCRIPT.UNI'))
OUT = os.path.join(HOME, '提取结果', '[PS2-JP]桜蘭高校ホスト部.txt')
CONT = 210
END_CMDS = {211, 212, 52, 53, 220, 221}
OPT_CMDS = {230, 231}
MACRO = re.compile('#?(?:Color|Scale|Pos|Speed|Kana|Font|Wait|Voice|Name)\\[[^\\]]*\\]')
QUOTE_HEAD = '「（『'
NAME_BAN = '。、…！？「」『』（）'
RE_RES = re.compile('^(?:[A-Za-z0-9_./\\\\:\\[\\]#&\\-]+|[a-z]{1,4}_[^\\x00-\\x7f]+)$')
UI_LABEL = {'グラフキャラ', 'グラフ経過', 'ハルヒ指名率', '行動機嫌タイプ', '行動機嫌値', '経過日数', '行動グループ', 'タッチグループ', '警告フラグ', '行動選択結果', '接客回避', '表示位置', 'キャラtemp', '左キャラ', '右キャラ', '中央キャラ', '音楽室キャラ'}
BANK_FILES = (7, 9, 10, 17)
CHAP = re.compile('^(?:第[０-９0-9]+話|エピローグ|プロローグ)(?:[\\u3000 ].*)?$')

def load():
    b = open(SRC, 'rb').read()
    n = struct.unpack_from('<I', b, 8)[0]
    files = [struct.unpack_from('<4I', b, 2048 + i * 16) for i in range(n)]
    return (b, files)

def parse_file(b, base, size):
    """返回该子文件的显示文本记录 [(off, text, cmd)]（含非文本过滤前的原文）"""
    end = base + size
    i = b.find(b'CODE_START_', base)
    if i < 0 or i > end:
        return []
    p = i + 24
    out = []
    while p + 4 <= end:
        L = struct.unpack_from('<I', b, p)[0]
        if L < 4 or p + L > end:
            break
        pay = b[p + 4:p + L]
        if len(pay) >= 40:
            descs = []
            for j in range(12, len(pay) - 15, 4):
                a, c, d, e = struct.unpack_from('<4I', pay, j)
                if a == 0 and d == 1 and (c * 4 == e) and (0 < e <= len(pay) - j - 16):
                    descs.append((j, e))
            if len(descs) == 1 and descs[0][0] + 16 + descs[0][1] + 12 == len(pay):
                j, e = descs[0]
                cmd, flag = struct.unpack_from('<2I', pay, len(pay) - 8)
                raw = pay[j + 16:j + 16 + e].rstrip(b'\x00')
                try:
                    t = raw.decode('cp932')
                except UnicodeDecodeError:
                    t = raw.decode('cp932', 'replace')
                if cmd in END_CMDS or cmd == CONT or cmd in OPT_CMDS or (cmd == 51) or CHAP.match(t):
                    out.append((p, t, cmd, flag))
        p += L
    return out

def main():
    b, files = load()
    lines = []
    stats = collections.Counter()
    seen = collections.Counter()
    quoted = collections.Counter()
    per_file = []
    for idx in range(len(files)):
        fid, st, sz, szb = files[idx]
        recs = parse_file(b, 4096 + st * 2048, szb)
        per_file.append(recs)
        for k, (off, text, cmd, flag) in enumerate(recs):
            t = MACRO.sub('', text)
            if cmd not in (CONT, 212) or len(t) > 10 or any((ch in t for ch in NAME_BAN)):
                continue
            if not t.strip() or RE_RES.match(t):
                continue
            seen[t] += 1
            j = k + 1
            while j < len(recs) and MACRO.sub('', recs[j][1]) == t:
                j += 1
            if j < len(recs) and MACRO.sub('', recs[j][1])[:1] in QUOTE_HEAD:
                quoted[t] += 1
    NAMES = {t for t, c in seen.items() if quoted[t] / c >= 0.9}
    NAMES.add('？？？')
    chap_seen = set()
    for idx, recs in enumerate(per_file):
        box = []
        skip_opt = False

        def name_at(k):
            t = MACRO.sub('', recs[k][1])
            if t in NAMES:
                return True
            off, t, cmd, flag = recs[k]
            t = MACRO.sub('', t)
            if cmd not in (CONT, 212) or len(t) > 10 or any((ch in t for ch in NAME_BAN)):
                return False
            j = k + 1
            while j < len(recs) and MACRO.sub('', recs[j][1]) == t:
                j += 1
            return j < len(recs) and MACRO.sub('', recs[j][1])[:1] in QUOTE_HEAD
        for k, (off, text, cmd, flag) in enumerate(recs):
            t = MACRO.sub('', text)
            stats['rec'] += 1
            if not t.strip() or RE_RES.match(t) or t in UI_LABEL:
                stats['res'] += 1
                continue
            if cmd in OPT_CMDS:
                if 'スキップしますか' in t or skip_opt:
                    skip_opt = True
                    stats['sysopt'] += 1
                    if k + 1 >= len(recs) or recs[k + 1][2] not in OPT_CMDS:
                        skip_opt = False
                    continue
                is_first = not (k > 0 and recs[k - 1][2] in OPT_CMDS)
                if is_first:
                    box.append(t)
                    lines.append(''.join(box))
                    box = []
                else:
                    lines.append(t)
                stats['opt'] += 1
                continue
            if not box and name_at(k):
                stats['name'] += 1
                continue
            if cmd == 51:
                run = k > 0 and recs[k - 1][2] == 51 or (k + 1 < len(recs) and recs[k + 1][2] == 51)
                if run:
                    stats['t33run'] += 1
                    continue
                box.append(t)
                lines.append(''.join(box))
                box = []
                stats['t33'] += 1
                continue
            if CHAP.match(t):
                if box:
                    lines.append(''.join(box))
                    box = []
                if t not in chap_seen:
                    chap_seen.add(t)
                    lines.append(t)
                    stats['chap'] += 1
                continue
            box.append(t)
            if cmd in END_CMDS:
                lines.append(''.join(box))
                box = []
                stats['line'] += 1
        if box:
            lines.append(''.join(box))
            stats['line'] += 1
    bank_seen = set()
    for idx in BANK_FILES:
        fid, st, sz, szb = files[idx]
        seg = b[4096 + st * 2048:][:szb]
        for m in re.finditer(b'(?:(?:[\\x81-\\x84\\x88-\\x9f\\xe0-\\xea][\\x40-\\x7e\\x80-\\xfc])|#n|#N)+', seg):
            try:
                t = m.group().decode('cp932').replace('#n', '')
            except UnicodeDecodeError:
                continue
            if '�' in t or not re.search('[\\u3040-\\u9fff]', t):
                continue
            if t.strip() and t not in bank_seen and (t not in NAMES):
                bank_seen.add(t)
                lines.append(t)
                stats['bank'] += 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(stats, 'lines', len(lines))
if __name__ == '__main__':
    main()
