"""探针：把 RIFX(BE) 的 XMED 文本成员全量导出，供 DSL 判据分析。

结构（已验，见日报）：
  mmap 大端：u16 hdrLen / u16 entryLen(=20) / u32 count，条目 tag+u32 len+u32 off+u32 flags
  XMED 体＝若干「\\x00+<hex 长度>+,+<n 字节 cp932>」run；**首个以 0x0f 开头的 run 是字体名**，
  它之前的 run 全是正文（长文按 ~4K 字节分块，可能切断多字节字符 ⇒ 必须先拼字节再解码）。
"""
import io
import os
import re
import struct
import sys
REC = re.compile(b'\\x00([0-9A-Fa-f]{1,8}),')

def members(path):
    d = io.open(path, 'rb').read()
    o = d.find(b'mmap')
    if o < 0:
        raise SystemExit('no mmap')
    hl, el, cnt = struct.unpack_from('>HHI', d, o + 8)
    out = []
    for k in range(cnt):
        q = o + 8 + hl + k * el
        if q + el > len(d):
            break
        if d[q:q + 4] != b'XMED':
            continue
        ln, off = struct.unpack_from('>II', d, q + 4)
        body = d[off:off + ln]
        runs = [(int(m.group(1), 16), m.end()) for m in REC.finditer(body)]
        pay = [body[s:s + n] for n, s in runs]
        cut = next((i for i, p in enumerate(pay) if p[:1] == b'\x0f'), len(pay))
        raw = b''.join(pay[:cut])
        out.append((k, raw.rstrip(b'\x00').decode('cp932', 'replace')))
    return out

def main():
    d = sys.argv[1]
    ms = members(d)
    txt = '\x1e'.join((t for _, t in ms))
    out = os.path.splitext(d)[0] + '.members.txt'
    io.open(out, 'w', encoding='utf-8', newline='').write(txt)
    print('members %d / chars %d -> %s' % (len(ms), len(txt), out))
    tags = {}
    for t in txt:
        pass
    for m in re.finditer('<[^>\\r]{1,40}>', txt):
        s = m.group(0)
        key = re.sub('[^\\x00-\\x7f].*', '', s)
        key = re.sub('-?\\d+', 'N', key).split(',')[0]
        tags[key] = tags.get(key, 0) + 1
    for k, v in sorted(tags.items(), key=lambda x: -x[1])[:28]:
        print('  %-22s %5d' % (k, v))
if __name__ == '__main__':
    main()
