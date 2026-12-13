# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """恋愛番長2 MidnightLesson!!! (PSP-JP / Rejet×Otomate 2011) 剧本文本提取

容器链路
  ISO9660 -> PSP_GAME/USRDIR/INSTALL.CPK            [CRI CPK v3 (@UTF)]
    CPK 内 script/<id> = 裸 STCM2L 脚本（234 个，无 UNI2 外层）
  STCM2L 文件: "STCM2L Nov 22 2011 14:13:51" + ... + "CODE_START_\x00" + 24 -> op 链
    op = [u32 size][payload(size-4)]
    文本记录 payload 尾部锚定 = [u32 0][u32 cmd][u32 flag]
      记录体 = [u32 addr][u32 style]*n [u32 0][u32 L/4][u32 1][u32 L][cp932 text]
      => k + 16 + L == len(payload) - 12

本作 cmd 语义（实证，与同族各作不同）
  k==12 cmd==0xd3  flag=0 -> 正文框末（一次点击） 25,210 条，89% 以句末标点收尾
  k==12 cmd==0x228 flag=1 -> 同框软换行续行 24,612 条，75% 句中截断
  k==12 cmd==0x2d2(282)/0x9a(13)/0x7a(2)/0x226(1)/0x2ad(1) -> 框末变体
  k==12 其余（0x0/0x5/0x33/0x34/0x35/0x67/0x66/0x6f/0xa0 ...） -> 符号/资源名，剔
  cmd∈{0xe6,0xe7} 且 k>=24 -> 选项（0xe7=308 / 0xe6=289，显示顺序 e7 先 e6 后）
    ⚠ script/1001 = シーン選択メニュー（プロローグ／〇〇番長ＥＤ１…）⇒ 菜单表，整文件不收

字体替换槽（不信 cp932；本作与 1 作同字体改画）
  0x8154(ゝ)->？  0x8155(ゞ)->！  0x8490(ю)->１０
主角宏： #Name[1]=姓(40) / #Name[2]=名(709)
"""
    import struct, os, re, sys, json, collections
    HOME = os.environ.get('VNTRANS_HOME', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    SRC = os.environ.get('KB2_SRC', os.path.join(HOME, __import__('os').environ.get('PRETRANS_PATH_5BC5F0FE1153', 'work'), 'cpk', 'script'))
    OUT = os.environ.get('KB2_OUT', os.path.join(HOME, '提取结果', '[PSP-JP]恋愛番長2 MidnightLesson!!!_全文本.txt'))
    TXT_END = {211, 722, 154, 122, 550, 685}
    TXT_CONT = {552}
    OPT_CMDS = {230, 231}
    SKIP_FILES = {'0', '999', '1001', '1100', '1101', '1102', '1103', '1104', '1311', '1511', '1525', '1624'}
    NAME = {'#Name[1]': '主人公', '#Name[2]': '主人公'}
    SLOT = {'ゝ': '？', 'ゞ': '！'}
    SLOT_UNRESOLVED = {'Г', 'Д', 'З', 'П', 'Р', 'С', 'Т', 'У', 'Ц', 'Ч', 'Ю', 'б', 'в', 'н', 'т', 'ю'}
    UNRES = '〔未解析〕'
    SLOTMAP = os.path.join(HOME, 'tools', 'koibann2_slotmap.json')
    JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')
    ASCII_ONLY = re.compile('^[\\x20-\\x7e]+$')
    MACRO = re.compile('#Name\\[[12]\\]')

    def file_ops(p):
        d = open(p, 'rb').read()
        c = d.find(b'CODE_START_\x00')
        if c < 0:
            return []
        i, out = (c + 24, [])
        while i + 4 <= len(d):
            bs = struct.unpack_from('<I', d, i)[0]
            if bs == 0 or bs % 4 or i + bs > len(d):
                break
            out.append(d[i + 4:i + bs])
            i += bs
        return out

    def rec_of(pay):
        """尾部锚定：返回 (k, text, cmd, flag) 或 None"""
        n = len(pay)
        if n < 28 or pay[n - 12:n - 8] != b'\x00\x00\x00\x00':
            return None
        cmd, flag = struct.unpack_from('<II', pay, n - 8)
        for k in range(12, min(n - 16, 208), 4):
            if pay[k:k + 4] != b'\x00\x00\x00\x00':
                continue
            nn, one, L = struct.unpack_from('<III', pay, k + 4)
            if one != 1 or L < 4 or L > 8192 or L % 4 or (nn != L // 4):
                continue
            if k + 16 + L != n - 12:
                continue
            raw = pay[k + 16:n - 12].rstrip(b'\x00')
            if not raw:
                return None
            if any((b >= 253 for b in raw)):
                return None
            try:
                s = raw.decode('cp932')
            except Exception:
                return None
            if not s or '�' in s or any((ord(c) < 32 for c in s)):
                return None
            return (k, s, cmd, flag)
        return None

    def load_slotmap():
        """读 tools/koibann2_slotmap.json 里已人工填好的 value（未填=仍输出〔未解析〕）。"""
        m = {}
        try:
            j = json.load(open(SLOTMAP, encoding='utf-8'))
            for code, v in j.items():
                val = (v or {}).get('value')
                if val:
                    m[bytes.fromhex(code).decode('cp932')] = str(val)
        except Exception as e:
            print('[slotmap]', e, file=sys.stderr)
        return m
    SLOT_FILL = load_slotmap()

    def clean(s):
        s = MACRO.sub(lambda m: NAME[m.group(0)], s)
        s = s.replace('主人公\u3000主人公', '主人公')
        for k, v in SLOT.items():
            s = s.replace(k, v)
        for k in SLOT_UNRESOLVED:
            if k in SLOT_FILL:
                s = s.replace(k, SLOT_FILL[k])
            else:
                s = s.replace(k, UNRES)
        return s

    def main():
        files = sorted((f for f in os.listdir(SRC) if f not in SKIP_FILES), key=lambda x: int(x))
        lines, st = ([], collections.Counter())
        buf = []
        seq = []
        for f in files:
            for pay in file_ops(os.path.join(SRC, f)):
                r = rec_of(pay)
                if not r:
                    seq.append(None)
                    continue
                k, s, cmd, fl = r
                if k == 12 and JP.search(s):
                    seq.append(('t', cmd))
                    if cmd in TXT_CONT:
                        buf.append(clean(s))
                        st['cont'] += 1
                    else:
                        buf.append(clean(s))
                        lines.append(''.join(buf))
                        buf = []
                        st['line'] += 1
                elif cmd in OPT_CMDS and k >= 24 and JP.search(s):
                    seq.append(('o', cmd))
                    if buf:
                        lines.append(''.join(buf))
                        buf = []
                        st['flush_before_opt'] += 1
                    lines.append(clean(s))
                    st['opt'] += 1
                else:
                    seq.append(('x', cmd))
                    st['other'] += 1
        if buf:
            lines.append(''.join(buf))
            st['flush_tail'] += 1
        for i, it in enumerate(seq):
            if it and it[0] == 't' and (it[1] in TXT_CONT):
                nb = [seq[j] for j in (i - 1, i + 1) if 0 <= j < len(seq) and seq[j] and (seq[j][0] == 't')]
                st['cont_adj1' if len(nb) == 1 else 'cont_adj0' if not nb else 'cont_adj2'] += 1
        out = [l.strip() for l in lines]
        out = [l for l in out if l]
        ded = []
        for l in out:
            if ded and ded[-1] == l:
                st['dup_adj'] += 1
                continue
            ded.append(l)
        st['final'] = len(ded)
        print('files:', len(files), 'stats:', dict(st), file=sys.stderr)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as fh:
            fh.write('\n'.join(ded) + '\n')
        print('->', OUT, file=sys.stderr)
    if __name__ == '__main__':
        main()
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
