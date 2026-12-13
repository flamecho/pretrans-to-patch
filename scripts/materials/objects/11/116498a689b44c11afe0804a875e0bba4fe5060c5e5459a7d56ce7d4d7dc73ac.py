raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, os, sys, importlib.util, collections
spec = importlib.util.spec_from_file_location('mx', _ptp_config.value('input_5895a465ee'))
mx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mx)
OUT = _ptp_config.value('input_518f229183')
reg = open(os.path.join(OUT, 'region_74e000.bin'), 'rb').read()
SCRIPT = reg[3160:]
print('script bytes', len(SCRIPT))
P = mx.parse_exec(SCRIPT)
print('funcs', len(P['FUNCS']), 'vmdata', len(P['VM_DATA']), 'vmcode', len(P['VM_CODE']), 'strt', len(P['STRT']), 'idx', len(P['vIdx']))
print('maliescenario:', [c for n, i, c in P['FUNCS'] if n == 'maliescenario'])
print('_ms_message:', [i for n, i, c in P['FUNCS'] if n == '_ms_message'])
msgs, gs = mx.walk_script(P, 'XXXX')
print('raw messages:', len(msgs))
cnt12 = sum((1 for m in msgs if '\x07\x0c' in m))
codes = collections.Counter()
for m in msgs:
    for ch in m:
        o = ord(ch)
        if o < 32:
            codes[o] += 1
print('0x07 0x0C name-macro msgs:', cnt12)
print('control codes:', sorted(((hex(k), v) for k, v in codes.items())))
print('=== first 30 decoded (name=XXXX) ===')
n = 0
for m in msgs:
    t = mx.decode_text(m, 'XXXX')
    if t:
        print('   ', t[:90])
        n += 1
        if n >= 30:
            break
os.makedirs(_ptp_config.value('input_7a03f717f3'), exist_ok=True)
with open(_ptp_config.value('input_98e32ebff6'), 'w', encoding='utf-8') as f:
    for m in msgs:
        f.write(m.replace('\n', '\\n') + '\n')
print('saved raw_msgs.txt')
