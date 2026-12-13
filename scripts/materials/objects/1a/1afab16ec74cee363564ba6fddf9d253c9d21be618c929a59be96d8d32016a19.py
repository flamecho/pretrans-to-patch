# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""いざ、出陣！恋戦 data.cpk → 剧本流还原

★本作 CPK 的数据区不是「一文件一块」，而是**全部文件串接成一条逻辑字节流**，
  再按 2048 B 切成块；每块或原样存储、或独立 CRILAYLA 压缩（块首 magic 自述）。
  TOC 的 FileOffset/FileSize 因此只对「块」有意义（比文件粒度粗）⇒ 必须按流还原后
  以每文件首行注释 `; <name>.ks` 切分。这是最初按「条目=文件」解包只有 42% 成功的原因。

CRILAYLA（kuriimu2 CrilaylaDecoder.cs 为准）：
  magic[8] + u32 明文长度(不含 0x100 前缀) + u32 压缩流长度 + 压缩流 + 0x100 原样前缀
  count 为变长编码（2/3/5/8 阶梯 + 3）

Public preparation: the third-party algorithm/table portions named in catalog.json are omitted; their call sites require a separately acquired compatible provider. No platform/title key database is bundled."""

def _pretrans_external(variable, symbol, *args, **kwargs):
    """Load an explicitly selected adapter; no third-party algorithm is bundled."""
    import os, importlib
    module = os.environ.get(variable)
    if not module:
        raise ImportError('Provide a separately acquired compatible adapter module in ' + variable + '; symbol: ' + symbol)
    return getattr(importlib.import_module(module), symbol)(*args, **kwargs)
import os
import struct
import sys
CONTENT_OFFSET = 280576

def crilayla(*args, **kwargs):
    return _pretrans_external('PRETRANS_PROVIDER_84026158D1A7', 'crilayla', *args, **kwargs)

def main():
    cpk = sys.argv[1]
    out = sys.argv[2]
    data = open(cpk, 'rb').read()
    stream = bytearray()
    o = CONTENT_OFFSET
    blocks = 0
    comp = 0
    while o + 16 < len(data):
        if data[o:o + 8] == b'CRILAYLA':
            us, cs = struct.unpack_from('<II', data, o + 8)
            stream += crilayla(data[o:o + 16 + cs + 256])
            comp += 1
            span = (16 + cs + 256 + 2047) // 2048 * 2048
            o += max(2048, span)
        else:
            stream += data[o:o + 2048]
            o += 2048
        blocks += 1
    while stream and stream[-1] == 0:
        stream.pop()
    with open(out, 'wb') as fh:
        fh.write(stream)
    print('blocks', blocks, 'crilayla', comp, 'stream bytes', len(stream))
if __name__ == '__main__':
    main()
