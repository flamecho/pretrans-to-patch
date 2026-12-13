"""Sullyland Nursery Rhyme —— 用語辞典 / 系统 UI 文本提取。"""
import re
import os
import glob
import io
import sys
import struct
import stcm2
TEXTY = re.compile('[\\u3000-\\u303f\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')
RE_TAG = re.compile('#([A-Za-z]+)\\[([^\\]]*)\\]')

def clean(s):
    """#n -> 换行；去掉装饰标签；#Name[1] -> アマネ。"""
    s = s.replace('#n', '\n')
    s = RE_TAG.sub(lambda m: 'アマネ' if m.group(1) == 'Name' else '', s)
    return s.strip()

def glossary_names(srcdir):
    names = []
    for num in sorted(set(range(50, 65)) | set(range(100, 116)) | set(range(201, 211)) | set(range(301, 310)) | set(range(401, 412)) | set(range(501, 512)) | set(range(601, 608)) | {1000}):
        p = os.path.join(srcdir, '%03d.DAT' % num)
        if not os.path.exists(p):
            continue
        for i, L, s, cls, kind, seq, node in stcm2.scan(p):
            if cls == 'node' and node is not None and (1000 <= node <= 1099):
                if TEXTY.search(s) and s not in names:
                    names.append(s)
    return names

def parse_dictionary(path, names):
    """dbDictionary.gbin 结构：
       头部 32B 参数区 + (count × 40B 条目表) + 字符串区
       条目 = [u64 id][u64 类别][u64 名称偏移][u64 读音偏移][u64 说明偏移]（相对字符串区）
       读音偏移 == 名称偏移 时表示无读音。
    """
    d = open(path, 'rb').read()
    base = None
    for nm in names:
        k = d.find(nm.encode('utf-8') + b'\x00')
        if k >= 0 and (base is None or k < base):
            base = k
    if base is None:
        return []
    count = (base - 32) // 40
    blob = d[base:]

    def text_at(off, end):
        seg = blob[off:end]
        z = seg.find(b'\x00')
        if z >= 0:
            seg = seg[:z]
        return seg.decode('utf-8', 'replace')
    recs = [struct.unpack_from('<5Q', d, k * 40) for k in range(count)]
    entries = []
    for k, (eid, cat, noff, roff, doff) in enumerate(recs):
        end = recs[k + 1][2] if k + 1 < count else len(blob)
        if roff == noff:
            name = text_at(noff, doff)
            reading = ''
        else:
            name = text_at(noff, roff)
            reading = text_at(roff, doff)
        desc = text_at(doff, end)
        entries.append({'name': name, 'reading': reading, 'desc': [desc]})
    return entries

def parse_gstr(path):
    d = open(path, 'rb').read()
    out = []
    i = 0
    n = len(d)
    while i < n:
        j = d.find(b'\x00', i)
        if j < 0:
            break
        s = d[i:j]
        if s.startswith(b'IDS_'):
            i = j + 1
            j2 = d.find(b'\x00', i)
            if j2 < 0:
                break
            v = d[i:j2]
            if not v.startswith(b'IDS_'):
                try:
                    out.append((s.decode('utf-8'), v.decode('utf-8')))
                except Exception:
                    pass
                i = j2 + 1
            else:
                out.append((s.decode('utf-8'), ''))
        else:
            i = j + 1
    return out

def glossary_lines(entries):
    """一条一行：【术语】说明（删去读音行；#n 直接合并）。"""
    out = []
    for e in entries:
        desc = clean(''.join(e['desc'])).replace('\n', '')
        out.append('【%s】%s' % (e['name'], desc))
    return out

def main():
    srcdir, sysroot, outdir = (sys.argv[1], sys.argv[2], sys.argv[3])
    os.makedirs(outdir, exist_ok=True)
    names = glossary_names(srcdir)
    entries = parse_dictionary(os.path.join(sysroot, 'DATABASE', 'dbDictionary.gbin'), names)
    glines = glossary_lines(entries)
    with io.open(os.path.join(outdir, 'Sullyland_Nursery_Rhyme_用語辞典.txt'), 'w', encoding='utf-8-sig', newline='\n') as fh:
        for ln in glines:
            fh.write(ln + '\n')
    print('glossary: %d entries (script terms %d)' % (len(glines), len(names)))
    rows = []
    for g in sorted(glob.glob(os.path.join(sysroot, 'DATABASE', '*.gstr'))):
        for k, v in parse_gstr(g):
            rows.append((os.path.basename(g), k, clean(v)))
    with io.open(os.path.join(outdir, 'Sullyland_Nursery_Rhyme_系统文本.txt'), 'w', encoding='utf-8-sig', newline='\n') as fh:
        for f, k, v in rows:
            fh.write('%s\t%s\t%s\n' % (f, k, v.replace('\n', ' / ')))
    print('system rows: %d' % len(rows))
if __name__ == '__main__':
    main()
