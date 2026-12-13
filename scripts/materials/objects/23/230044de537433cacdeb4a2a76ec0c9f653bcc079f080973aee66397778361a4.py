raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import io
import json
import struct
import sys
import zlib
from collections import Counter
from contextlib import redirect_stdout
W = Path(__file__).resolve().parent
R = W.parent / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
sys.path.insert(0, _ptp_config.value('input_474a7e30bc'))
import air_abc as A
source = W / 'selected' / 'GianTame.app' / 'Contents' / 'Resources'
swf = A.load_swf(source / 'GianTame.swf')
assert len(swf) == struct.unpack_from('<I', swf, 4)[0]
tags = A.swf_tags(swf)
for code, payload in tags:
    if code != 82:
        continue
    pos = payload.index(0, 4) + 1
    abc_data = payload[pos:]
    (R / 'GianTame.abc').write_bytes(abc_data)
    a = A.ABC(abc_data)
    print('ABC', a.end, len(a.d), 'classes', len(a.instances), 'methods', len(a.methods), 'bodies', len(a.bodies))
    assert a.end == len(a.d)
    with (R / 'abc_classes.txt').open('w', encoding='utf-8') as log:
        for ci, (name, sup, init, traits) in enumerate(a.instances):
            log.write(f'{ci} {a.mn(name)} super {a.mn(sup)} init {init}\n')
            log.write(repr([(a.mn(n), k, info) for n, k, info in traits]) + '\n')
    terms = ('Package', 'Scenario', 'message', 'Message', 'Script', 'select', 'Select', 'params', 'Load', 'load')
    with (R / 'abc_selected_methods.txt').open('w', encoding='utf-8') as log, redirect_stdout(log):
        for ci, (name, sup, init, traits) in enumerate(a.instances):
            cname = a.mn(name)
            if any((t in cname for t in terms)):
                print('=== CLASS', cname, 'super', a.mn(sup))
                A.dump_method(a, init)
                for n, k, info in traits:
                    if k in (1, 2, 3):
                        print('=== TRAIT', a.mn(n))
                        A.dump_method(a, info['mid'])
    print('Relevant classes written')
for path in (W / 'selected' / 'package.dat', source / 'stage.dat', source / 'system.dat'):
    data = path.read_bytes()
    print('DAT', path.name, len(data), data[:4].hex())
    dec = zlib.decompressobj(-15)
    try:
        first = dec.decompress(data[4:], 40000000)
        print('first stream', len(first), 'eof', dec.eof, 'unused', len(dec.unused_data), 'unconsumed', len(dec.unconsumed_tail), repr(first[:600]))
        (W / (path.stem + '_first_stream.bin')).write_bytes(first)
    except zlib.error as exc:
        print('raw deflate failed', exc)
