"""STCM2L 文本提取器 (猛獣たちとお姫様 for Nintendo Switch)

格式实证结论:
  * 每个字符串字段 = [u32 L][utf8 bytes][NUL][pad]
    L = align4(utf8len + 1)，L 恒为 4 的倍数
  * 记录之间夹着 VM 指令/对象字段（非字符串），需按 4 字节步进扫描
  * 剧情文本顺序 = 文件内出现顺序（已实证无 PE 乱序）
  * 说话人: 文本序列前的 `#Name[N]`（主角）或短人名记录（NPC）
"""
import struct
import re
A4 = lambda n: n + 3 & ~3
RE_HIRA = re.compile('[\\u3040-\\u309f]')
RE_KANA = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff]')
RE_JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')
RE_TEXTY = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60\\u2010-\\u2030]')
RE_PLACEHOLDER = re.compile('^#Name\\[(\\d+)\\]$')

def scan_strings(path):
    """返回 [(offset, L, text)]，按文件顺序。"""
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 16384 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    out.append((i, L, s))
        i += 4
    return out
RE_RES = re.compile('^(?:位置＿|ＦＭＭＳ|flg_|love_end|LOVE_|MPup|SPup|[a-z]{1,4}[-_][a-z0-9_]{1,12}|bg\\d+[a-z]?|frame|switch|sure\\d+|end$)')
RES_EXACT = {'特殊ウィンドウ', 'フレーム', '色変化判定', 'チャプタージャンプ', 'ノーマルエンド', 'モフモフ判定', 'おみや', '開始します。遊び方を確認しますか？', '遊び方を確認しない'}

def is_resource(s):
    if s in RES_EXACT:
        return True
    if RE_RES.match(s):
        return True
    return False

def is_dialog(s):
    """是否包含对白括号（对话行）"""
    return '「' in s or '」' in s or '『' in s or ('』' in s)

def is_narration(s):
    """是否旁白/心声（含（）包裹或不含「」的长日文句）"""
    return not is_dialog(s) and bool(RE_JP.search(s))

def main():
    import sys, glob, os
    src = sys.argv[1]
    recs = scan_strings(src)
    seq = []
    for o, L, s in recs:
        if is_resource(s):
            continue
        if not RE_TEXTY.search(s):
            continue
        seq.append((o, L, s))
    for o, L, s in seq:
        print(hex(o), L, repr(s))
if __name__ == '__main__':
    main()
