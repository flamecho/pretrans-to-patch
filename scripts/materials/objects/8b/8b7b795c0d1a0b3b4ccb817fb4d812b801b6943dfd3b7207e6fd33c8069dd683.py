"""Sullyland Nursery Rhyme —— 全剧本文本提取

输出规范（用户既定）：
  * 一次点击 = 一行；同一消息内的分行片段合并为一行
  * 保留原文日文，不翻译
  * 不输出说话人名前缀
  * `#Name[1]` -> 主角名（アマネ）
  * 行内装饰标签 #Color/#Type/#Scale/#Speed 丢弃；#Ruby[汉字,读法] 只留汉字
  * 选项与正文一起按序输出

引擎：Idea Factory STCM2L（Switch）
  字符串字段 [u32 L][UTF-8][NUL 补齐]
  16 字节记录头 [A][0][L/4][1]：
    A = 0x10 -> 字段记录，描述符 32B [0x40000000][字段id][0x17f][seq][0x10][0][L/4][1]
    前缀 [..][0x17f][..][0x10] + [0][1][1][4][node][0][L/4][1] -> 消息节点记录（48B）
    其余（12B 描述符 [0][L/4][1]）-> 续行记录
  字段 id：0x139=台词 0x183/0x184=说话人名 0x181=sureNN 其余=立绘/背景/标记
  同一消息内多条台词片段的 seq 连续（+1）；间隔即新消息
  消息节点记录中 node 1000..1099 = 用語辞典条目（另出，不进正文）
"""
import struct
import re
import os
import sys
import io
K_TEXT = 313
K_NAME = 387
K_NAME2 = 388
K_SURE = 385
HEROINE = {'1': 'アマネ'}
TEXTY = re.compile('[\\u3000-\\u303f\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff\\uff01-\\uff60\\u2010-\\u2030\\u2015\\u2026\\u2160-\\u217f]')
RE_TAG = re.compile('#([A-Za-z]+)\\[([^\\]]*)\\]')

def strip_tags(s):

    def rep(m):
        tag, arg = (m.group(1), m.group(2))
        if tag == 'Name':
            return HEROINE.get(arg, arg)
        if tag == 'Ruby':
            return arg.split(',')[0]
        return ''
    return RE_TAG.sub(rep, s).replace('\x00', '')

def extract(path, skip_offsets=()):
    d = open(path, 'rb').read()
    n = len(d)
    lines = []
    cur = []
    cur_seq = None
    cur_kind = None

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t:
                lines.append(t)
            cur.clear()
    i = 0
    prev_end = None
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if not (4 <= L <= 65536 and L % 4 == 0 and (i >= 48) and (i + 4 + L <= n)):
            i += 4
            continue
        t = d[i + 4:i + 4 + L].rstrip(b'\x00')
        s = None
        if t:
            try:
                s = t.decode('utf-8')
            except Exception:
                s = None
        if not s or not all((ord(c) >= 32 for c in s)):
            i += 4
            continue
        h8 = struct.unpack_from('<8I', d, i - 32)
        cls = None
        kind = None
        seq = None
        node = None
        if h8[0] == 1073741824 and h8[6] == L // 4 and (h8[7] == 1):
            cls = 'head'
            kind = h8[1]
            seq = h8[3]
        elif h8[0] == 0 and h8[1] == 1 and (h8[2] == 1) and (h8[3] == 4) and (h8[6] == L // 4) and (h8[7] == 1):
            cls = 'node'
            node = h8[4]
        else:
            m = struct.unpack_from('<4I', d, i - 16)
            if m[3] == 1 and m[2] == L // 4 and (m[1] == 0):
                cls = 'cont'
        if cls is None or any((lo <= i < hi for lo, hi in skip_offsets)):
            i += 4
            continue
        if cls == 'cont':
            if prev_end is None or i != prev_end + 12:
                i += 4
                continue
        prev_end = i + 4 + L
        if kind in (K_NAME, K_NAME2):
            flush()
            cur_seq = None
            cur_kind = None
        elif kind == K_SURE:
            flush()
            cur_seq = None
            cur_kind = None
        elif cls == 'head':
            if kind != K_TEXT:
                i += 4
                continue
            if not TEXTY.search(s):
                i += 4
                continue
            if cur and cur_kind == 'text' and (seq is not None) and (cur_seq is not None) and (seq == cur_seq + 1):
                cur.append(s)
            else:
                flush()
                cur.append(s)
            cur_seq = seq
            cur_kind = 'text'
        elif cls == 'node':
            if len(s) < 2:
                i += 4
                continue
            flush()
            cur_seq = None
            cur_kind = 'node'
            if node is not None and 1000 <= node <= 1099:
                i += 4
                continue
            if not TEXTY.search(s) or s.startswith('PC_'):
                i += 4
                continue
            cur.append(s)
        elif cls == 'cont':
            if cur_kind == 'node' and TEXTY.search(s):
                cur.append(s)
        i += 4
    flush()
    return lines
STORY_FILES = list(range(50, 65)) + list(range(100, 116)) + list(range(201, 211)) + list(range(301, 310)) + list(range(401, 412)) + list(range(501, 512)) + list(range(601, 608)) + [1000]

def main():
    srcdir, out = (sys.argv[1], sys.argv[2])
    all_lines = []
    for num in sorted(set(STORY_FILES)):
        p = os.path.join(srcdir, '%03d.DAT' % num)
        if not os.path.exists(p):
            continue
        skip = ((480000, 510000),) if num == 1000 else ()
        all_lines.extend(extract(p, skip))
    lines = [strip_tags(x).strip() for x in all_lines]
    lines = [x for x in lines if x and TEXTY.search(x)]
    dedup = []
    for x in lines:
        if dedup and dedup[-1] == x:
            continue
        dedup.append(x)
    with io.open(out, 'w', encoding='utf-8-sig', newline='\n') as fh:
        for x in dedup:
            fh.write(x + '\n')
    print('files=%d raw=%d lines=%d -> %s' % (len(STORY_FILES), len(all_lines), len(dedup), out))
if __name__ == '__main__':
    main()
