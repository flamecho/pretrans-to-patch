"""Un:BIRTHDAY SONG～愛を唄う死神～another record (PCSG00912) 剧本解析（本作专用）。

链路：pkg2zip -x <pkg> <zRIF> → psvpfsparser -i app/PCSG00912 → dec/data/sn.bin
      sn.bin = [u32 解压尺寸] + LZSS(0x1000 环／0xFEE 起点／8 token 一 flag)
      平铺 = 276 段 chunk 头表（16B/条：[u32 off][u32 size][8B 0]），chunk0 首 = 调试场景表（不收）

记录（L0）：
  开框  4F 0D 00 <u16 flag=1⇒名札>   4F 0A 00 <u16>
  名札  46 0D 00 <cp932> 00
  正文  45 FF FF <u16 seq> <cp932> 00     (18,664)
        47 FF FF <u16 seq> <cp932> 00     (1,143，叙述变体)
        45 0A 00 <u16 seq> <cp932> 00     (20)
  收框  4A FF FF 6A FF FF FF FF
  清框  49 FF FF FF FF  ← A 类：一次点击、换页
  等待  48 FF FF        ← B 类：不清框、正文续写同框
  选项  31 80 80 <u32 n> + n×(01 00 <u16 idx> 00 00 <u32 hash> <cp932> 00)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import re
import struct
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from ss_psv_extract import lzss

def load(path):
    d = open(path, 'rb').read()
    if path.lower().endswith('.dec'):
        return d
    size = struct.unpack('<I', d[:4])[0]
    return lzss(d, size, 4)

def dec(b):
    try:
        return b.decode('cp932')
    except UnicodeDecodeError:
        return None
TEXT_OPS = (b'E\xff\xff', b'G\xff\xff', b'E\n\x00')

def collect(o):
    """返回按偏移排序的 [(off, kind, text, name)]；kind: msg/opt。"""
    recs = []
    for pat in TEXT_OPS:
        pos = 0
        while True:
            i = o.find(pat, pos)
            if i < 0:
                break
            pos = i + 1
            s = i + 5
            e = o.find(b'\x00', s)
            if e < 0:
                continue
            t = dec(o[s:e])
            if t is None or not t:
                continue
            recs.append((i, 'msg', t))
    pos = 0
    while True:
        i = o.find(b'1\x80\x80', pos)
        if i < 0:
            break
        pos = i + 3
        n = struct.unpack_from('<I', o, i + 3)[0]
        if not 0 < n <= 8:
            continue
        q = i + 7
        ok = True
        items = []
        for _ in range(n):
            if o[q + 2:q + 4] != b'\x00\x00'[:2]:
                pass
            s = q + 10
            e = o.find(b'\x00', s)
            if e < 0 or e - s > 200:
                ok = False
                break
            t = dec(o[s:e])
            if t is None or not t:
                ok = False
                break
            items.append((q, t))
            q = e + 1
        if ok:
            for q, t in items:
                recs.append((q, 'opt', t))
    recs.sort(key=lambda r: r[0])
    return recs

def attach_names(o, recs):
    """把 46 0D 00 名札绑到其后第一条正文上（仅统计用）。"""
    out = []
    for off, kind, t in recs:
        name = None
        if kind == 'msg':
            j = o.rfind(b'F\r\x00', max(0, off - 64), off)
            if j >= 0:
                e = o.find(b'\x00', j + 3)
                if 0 <= e < off:
                    nm = dec(o[j + 3:e])
                    if nm and len(nm) <= 14:
                        name = nm
        out.append((off, kind, t, name))
    return out

def clean(t):
    t = t.replace('%N', '')
    return ''.join((c for c in t if ord(c) >= 32)).strip()

def build(o, recs):
    """按 49 清框分组；返回 [(kind, [seg...])]。"""
    frames = []
    cur = []
    last = None
    for off, kind, t, name in recs:
        if kind == 'opt':
            if cur:
                frames.append(('msg', [x[2] for x in cur]))
                cur = []
            frames.append(('opt', [t]))
            last = off
            continue
        if cur and b'I\xff\xff\xff\xff' in o[cur[-1][0]:off]:
            frames.append(('msg', [x[2] for x in cur]))
            cur = []
        cur.append((off, kind, t, name))
        last = off
    if cur:
        frames.append(('msg', [x[2] for x in cur]))
    return frames

def main():
    src = sys.argv[1]
    o = load(src)
    recs = attach_names(o, collect(o))
    frames = build(o, recs)
    rows = []
    n_multi = 0
    n_seg = 0
    for kind, segs in frames:
        segs = [clean(s) for s in segs]
        segs = [s for s in segs if s]
        if not segs:
            continue
        if kind == 'opt':
            rows.append(segs[0])
            continue
        n_seg += len(segs)
        if len(segs) == 1:
            rows.append(segs[0])
        else:
            n_multi += 1
            rows.extend(segs)
            rows.append(''.join(segs))
    txt = '\n'.join(rows) + '\n'
    dst = sys.argv[2] if len(sys.argv) > 2 else 'out.txt'
    os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
    open(dst, 'w', encoding='utf-8-sig', newline='\n').write(txt)
    print('平铺 %d B | 记录 %d | 框 %d | 段 %d | 多段框 %d | 输出行 %d' % (len(o), len(recs), len(frames), n_seg, n_multi, len(rows)))
    if '--stats' in sys.argv:
        ops = sum((1 for r in recs if r[1] == 'opt'))
        print('选项', ops)
if __name__ == '__main__':
    main()
