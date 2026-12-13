"""P4 探查 1-test.bytes 顶层 msgpack 结构。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
import msgpack
p = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_607423046a')
import glob, os
if not os.path.exists(p):
    p = _ptp_config.value('input_aefc57310d')
b = open(p, 'rb').read()
print('size', len(b), 'head', b[:8].hex())
up = msgpack.Unpacker(raw=False, strict_map_key=False)
up.feed(b)
items = []
try:
    for it in up:
        items.append(it)
except Exception as e:
    print('ERR at item', len(items), e)
print('items', len(items))
for i, it in enumerate(items[:5]):
    print(i, type(it).__name__, len(it) if hasattr(it, '__len__') else it)
ext = items[0] if items else b''
print('ext type? first item:', type(ext))
if isinstance(ext, msgpack.ExtType):
    print('ext code', ext.code, 'len', len(ext.data))
    print('ext hex', ext.data.hex())
    d = ext.data
    vals = []
    for i in range(0, len(d) - 2, 3):
        if d[i] == 205:
            vals.append(struct.unpack('>H', d[i + 1:i + 3])[0])
    print('u16 vals', vals)
    print('sum', sum(vals))
rest = [x for x in items[1:]]
print('block lens', [len(x) for x in rest])
for i, blk in enumerate(rest[:3]):
    print('blk', i, len(blk), blk[:48].hex())
