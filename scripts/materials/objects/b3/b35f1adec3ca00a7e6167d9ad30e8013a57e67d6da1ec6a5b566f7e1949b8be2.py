# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """XCI / NSP → 逐个 NCA 落盘（按 title 目录分），供后续流式取 romfs。"""
    import os, struct, sys, shutil
    XCI_DIR = os.path.join(os.environ.get('VNTRANS_HOME', os.getcwd()), 'src')
    OUT = __import__('os').environ.get('PRETRANS_PATH_C0B8828EEEBA', 'work')

    def find_xci():
        for f in os.listdir(XCI_DIR):
            if 'Distorted' in f and f.lower().endswith('.xci'):
                return os.path.join(XCI_DIR, f)
        raise SystemExit('xci not found')

    def hfs0(fo, off):
        fo.seek(off)
        h = fo.read(1024)
        assert h[:4] == b'HFS0', h[:4]
        n = struct.unpack('<I', h[4:8])[0]
        stsz = struct.unpack('<I', h[8:12])[0]
        st = 16 + n * 64
        ents = []
        for i in range(n):
            e = h[16 + i * 64:80 + i * 64]
            o, s, no = struct.unpack('<QQQ', e[:24])
            name = h[st + no:st + no + 64].split(b'\x00')[0].decode()
            ents.append((name, o, s))
        return (ents, off + st + stsz)

    def main():
        path = find_xci()
        size = os.path.getsize(path)
        os.makedirs(OUT, exist_ok=True)
        with open(path, 'rb') as fo:
            root, root_data = hfs0(fo, 61440)
            print('root', root, 'root_data', hex(root_data))
            sec_off = None
            for name, o, s in root:
                if name == 'secure':
                    sec_off = root_data + o
            print('secure at', hex(sec_off))
            ents, data = hfs0(fo, sec_off)
            print('data_start', hex(data), 'remain', hex(size - data))
            for name, o, s in ents:
                abs_off = data + o
                print(name, hex(abs_off), hex(s), 'end', hex(abs_off + s))
                dst = os.path.join(OUT, '%s.nca' % name.replace('.nca', ''))
                with open(dst, 'wb') as g:
                    fo.seek(abs_off)
                    left = s
                    while left:
                        b = fo.read(min(1 << 22, left))
                        if not b:
                            break
                        g.write(b)
                        left -= len(b)
                print('  ->', dst, os.path.getsize(dst))
    main()
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
