"""ふしぎ遊戯 朱雀異聞 (PS2 / Otomate-Idea Factory / SLPM-669.99) 本文抽出

容器链路
  ISO9660 -> UNION/SCRIPT.UNI  [CRI UNI2]
    UNI2 : "UNI2" + u32(0x10000) + u32 count + ...
    FAT  : 0x810 起 16B/条 = [fid][startCluster][sizeClusters][sizeBytes]
    子文件: [0x1000 前置表][STCM2 脚本 @ +0x1000]
  STCM2 头: +0x00 generator("STCM2 File Make By Minku 07.0") ; +0x20 exports 偏移
            -> "CODE_START_\x00" -> 代码段 = 该串偏移 + 24
  代码段 = opcode 链 [u32 size][payload]，payload 内文本记录自定界：
      [0][n][1][L][cp932 text][pad]   n = L/4，L = 字节数
  文本记录之后紧跟 4B 0 + 下一个 opcode id（本工具读 pay[end+4]）：
      0xd2 (210) = 同框内还有下一行（软换行）
      其他(0xd3/0x9a/0x34/0x33/0x35 ...) = 换框（一次点击）
      0xe6/0xe7 (230/231) = 选项文本
  k（记录在 payload 内的偏移）= 12 ⇒ 正文行；= 24 ⇒ 名札 / 选项（有额外 2 个样式字段）
    名札 = 29 个固定人名 + #Name[n] 宏，紧邻后随正文 ⇒ 丢弃（不加前缀）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import os
import re
import sys
import collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, _ptp_config.value('input_250b6457e5'), 'UNION', 'SCRIPT.UNI')
OUT = os.path.join(ROOT, '提取结果', '[PS2-JP]ふしぎ遊戯 朱雀異聞.txt')
A4 = lambda n: n + 3 & ~3
JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')
RE_MACRO = re.compile('^#Name\\[(\\d)\\]$')
RE_RES = re.compile('^[A-Za-z0-9_\\-./]+$')
HERO = {'1': '鳳', '2': 'まどか'}
STORY_FIDS = list(range(100, 146))
TEXT_CONT = 210
OPT_OPS = (230, 231)
DROP_EXACT = {'処理開始', '処理開始\\n', '処理開始\n', '\\n', '\u3000', '選択してください'}
TITLE_MENU = {'プロローグをスキップする', 'プロローグをスキップしない', 'おまけシナリオ\u3000朱雀編', 'おまけシナリオ\u3000青龍編'}

def scan(pay):
    res = []
    for k in range(0, len(pay) - 16 + 1, 4):
        if struct.unpack_from('<I', pay, k)[0] != 0:
            continue
        nn = struct.unpack_from('<I', pay, k + 4)[0]
        one = struct.unpack_from('<I', pay, k + 8)[0]
        L = struct.unpack_from('<I', pay, k + 12)[0]
        if one != 1 or L < 4 or L > 4096 or L % 4 or (nn != L // 4):
            continue
        end = k + 16 + L
        if end > len(pay):
            continue
        raw = pay[k + 16:end].rstrip(b'\x00')
        if not raw or A4(len(raw) + 1) != L:
            continue
        try:
            s = raw.decode('cp932')
        except Exception:
            continue
        if not s or any((ord(c) < 32 for c in s)):
            continue
        nx = struct.unpack_from('<I', pay, end + 4)[0] if end + 8 <= len(pay) else -1
        res.append((k, s, nx))
    return res

def load_index(d):
    n = struct.unpack_from('<I', d, 8)[0]
    return {struct.unpack_from('<4I', d, 2064 + 16 * i)[0]: struct.unpack_from('<4I', d, 2064 + 16 * i) for i in range(n)}

def file_recs(d, ents, fid):
    _, cl, _, _ = ents[fid]
    B = cl * 2048 + 4096
    if d[B:B + 5] != b'STCM2':
        return []
    exp = struct.unpack_from('<I', d, B + 32)[0]
    c = d.find(b'CODE_START_', B, B + exp)
    if c < 0:
        return []
    i, out = (c + 24, [])
    while i + 4 <= len(d):
        bs = struct.unpack_from('<I', d, i)[0]
        if bs == 0 or bs % 4 or i + bs > len(d):
            break
        out += scan(d[i + 4:i + bs])
        i += bs
    return out

def named(s):
    if not s:
        return False
    if RE_MACRO.match(s.strip()):
        return True
    return False

def build():
    d = open(SRC, 'rb').read()
    ents = load_index(d)
    lines, stats = ([], collections.Counter())
    for fid in STORY_FIDS:
        buf = []
        for k, s, nx in file_recs(d, ents, fid):
            if nx in OPT_OPS and k == 24:
                if s.strip() in DROP_EXACT or s.strip() == '選択してください':
                    stats['sysopt'] += 1
                    continue
                if s.strip() in TITLE_MENU:
                    stats['titlemenu'] += 1
                    continue
                if buf:
                    lines.append(''.join(buf))
                    buf = []
                lines.append(s)
                stats['opt'] += 1
                continue
            if k == 24:
                stats['plate'] += 1
                continue
            if k != 12:
                stats['other'] += 1
                continue
            st = s.strip()
            if st in DROP_EXACT:
                stats['sys'] += 1
                continue
            if not s.strip() or RE_RES.match(s):
                stats['nonjp'] += 1
                continue
            if buf and s.startswith('\u3000'):
                s = s[1:]
            buf.append(s)
            if nx != TEXT_CONT:
                lines.append(''.join(buf))
                buf = []
        if buf:
            lines.append(''.join(buf))
    return (lines, stats)
RE_TAG = re.compile('#(?:Scale|Color|Pos|Effect|Speed|Blend)\\[[^\\]]*\\]')

def clean(s):
    for i, nm in HERO.items():
        s = s.replace('#Name[%s]' % i, nm)
    s = RE_TAG.sub('', s).replace('#n', '')
    return s.strip()

def main():
    lines, stats = build()
    out = [clean(l) for l in lines]
    out = [l for l in out if l]
    print('lines=%d' % len(out), dict(stats), file=sys.stderr)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('->', OUT, file=sys.stderr)
if __name__ == '__main__':
    main()
