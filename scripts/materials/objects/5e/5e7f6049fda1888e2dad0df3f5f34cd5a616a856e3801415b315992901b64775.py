# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """アンジェリーク 魔恋の六騎士 (PSP/ULJM05986) UNION.CPK 解包
- 条目名＝纯数字 ID（对应 EBOOT 内 %s/%05d：system/sub/script/back/chara/etc/sound）
- CRILAYLA 解压 -> STCM2L 脚本落到 <caller-work-directory>/script/<id>.bin，其余按类型统计
用法: python tools/anki_unpack.py <lo> <hi>
"""
    import sys, os, struct, collections
    sys.path.insert(0, __import__('os').environ.get('PRETRANS_PATH_604CD7317E62', 'input/tools'))
    import cpk
    SRC = __import__('os').environ.get('PRETRANS_PATH_0BC25A5860A9', 'input/UNION.CPK')
    OUT = __import__('os').environ.get('PRETRANS_PATH_2A0DC741D78D', 'work')
    os.makedirs(OUT, exist_ok=True)
    c = cpk.CPK(SRC)
    lo, hi = (int(sys.argv[1]), int(sys.argv[2]))
    cnt = collections.Counter()
    sc = []
    for e in c.entries[lo:hi]:
        try:
            c.f.seek(e['offset'])
            b = c.f.read(e['FileSize'])
            if b[:8] == b'CRILAYLA':
                us = struct.unpack_from('<I', b, 8)[0]
                if us <= 0 or us > 20000000:
                    cnt['BADHDR'] += 1
                    continue
                d = cpk.crilayla_decompress(b)
            else:
                d = b
            if d[:6] == b'STCM2L':
                open(os.path.join(OUT, '%05d.bin' % e['id']), 'wb').write(d)
                sc.append((e['id'], len(d)))
                cnt['STCM2L'] += 1
            elif d[:4] in (b'GIM2', b'ART2'):
                cnt['IMG'] += 1
            elif d[:4] == b'CPK ':
                cnt['CPK'] += 1
                open(os.path.join(OUT, 'nested_%05d.cpk' % e['id']), 'wb').write(d)
            else:
                cnt['o:' + d[:4].hex()] += 1
            del d, b
        except Exception:
            cnt['ERR'] += 1
    print('[%d:%d]' % (lo, hi), cnt.most_common(8))
    print('STCM2L ids:', [i for i, _ in sc][:20], '...' if len(sc) > 20 else '')
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
