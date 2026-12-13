"""P4: 在正式剧本 bundle 上验证 MessagePack 闭合。"""
import sys, io, re
import msgpack
import UnityPy
JP = re.compile('[\u3040-ヿ一-鿿]')

def load(bundle):
    env = UnityPy.load(bundle)
    for o in env.objects:
        if o.type.name == 'TextAsset':
            d = o.read()
            return (o.peek_name() if hasattr(o, 'peek_name') else '', d.m_Script.encode('utf-8', 'surrogateescape') if isinstance(d.m_Script, str) else d.m_Script)
    return (None, None)

def main(p):
    name, raw = load(p)
    raw = bytes(raw)
    print('asset', name, 'size', len(raw), 'head', raw[:8].hex())
    a = msgpack.unpackb(raw, raw=True, strict_map_key=False)
    print('top array len', len(a))
    bins = [x for x in a if isinstance(x, (bytes, bytearray))]
    ext = [x for x in a if isinstance(x, msgpack.ExtType)]
    print('bins', len(bins), 'ext', [(e.code, len(e.data)) for e in ext])
    for skip in (0, 1, 2, 3, 4):
        s = b''.join((c[skip:] for c in bins))
        up = msgpack.Unpacker(raw=True, strict_map_key=False)
        up.feed(s)
        try:
            v = next(up)
            print('skip', skip, 'OK type', type(v).__name__, 'items', len(v) if hasattr(v, '__len__') else v, 'consumed', up.tell(), '/', len(s))
        except Exception as e:
            print('skip', skip, 'ERR', e)
if __name__ == '__main__':
    main(sys.argv[1])
