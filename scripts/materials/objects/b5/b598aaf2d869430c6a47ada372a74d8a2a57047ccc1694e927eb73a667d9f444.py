# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    from pathlib import Path
    import re, struct, sys
    import bktr_romfs as B
    from _lib.hoshioji_romfs import Romfs
    from nca_stream_romfs import SecRomfs, parse_romfs
    p = Path(sys.argv[1])
    w = Path(sys.argv[2])
    k = B.load_keys(__import__('os').environ.get('PRETRANS_PATH_5391BB95C47F', 'caller.keys'))
    es = B.pfs0_list(str(p))
    nn, o, l = max(es, key=lambda x: x[2])
    name, to, tl = next((x for x in es if x[0].endswith('.tik')))
    with p.open('rb') as fp:
        fp.seek(to)
        (w / 'source.tik').write_bytes(fp.read(tl))
    a = B.Nca(str(p), k, str(w / 'source.tik'), off=o, size=l)

    class Reader:

        def read(self, sid, o, n):
            return verified.read(o - lv[-1][0], n)
    with a.f:
        sid, = [i for i, f in enumerate(a.fsh) if f[8:12] == b'IVFC']
        reader = B.pick_romfs_reader(a, sid)
        f = a.fsh[sid]
        lv = [struct.unpack_from('<QQI', f, 24 + i * 24) for i in range(6)]
        verified = Romfs(reader.read, lv, f[200:232])
        u = Reader()
        u.levels = {sid: (b'IVFC', lv, struct.unpack_from('<QQ', f, 376))}
        v = SecRomfs(u, sid)
        es, _ = parse_romfs(v)
        bundle_by_name = {Path(n).name: (o, s) for n, o, s in es if n.endswith('.bundle')}
        romfs = {n: (o, s) for n, o, s in es}
        cab = v.read(*romfs['Data/StreamingAssets/aa/catalog.bin'])
        read_u32 = lambda at: struct.unpack_from('<I', cab, at)[0]
        script_bundles = {}
        for m in re.finditer(b'Scripts/(?:EV[0-9_]+|sandbox)', cab):
            at = m.start()
            size = read_u32(at - 4)
            key = cab[at:at + size].decode('ascii')
            if not re.fullmatch('Scripts/(?:EV[0-9_]+|sandbox)', key):
                continue
            deps = at - 12
            assert read_u32(deps - 4) == 8
            ref = read_u32(deps)
            primary = read_u32(ref)
            assert read_u32(primary - 4) == 39
            bundle = cab[primary:primary + 39].decode('ascii')
            assert re.fullmatch('[0-9a-f]{32}\\.bundle', bundle)
            script_bundles.setdefault(bundle, []).append(key)
        dest = w / 'verified_scripts'
        dest.mkdir(exist_ok=True)
        for bundle, keys in script_bundles.items():
            (dest / bundle).write_bytes(v.read(*bundle_by_name[bundle]))
            print(bundle, ','.join(keys))
        print('verified bundles', len(script_bundles), 'data blocks', len(verified.checked))
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
