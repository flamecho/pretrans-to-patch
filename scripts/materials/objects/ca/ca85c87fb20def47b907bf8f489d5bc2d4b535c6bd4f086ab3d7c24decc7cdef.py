raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, os, sys
sys.path.insert(0, _ptp_config.value('input_8c5b0c4d5e'))
import importlib.util
spec = importlib.util.spec_from_file_location('mx', _ptp_config.value('input_eb948211ed'))
mx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mx)
OUT = _ptp_config.value('input_829fa18cb6')
mem = open(os.path.join(OUT, 'mem.bin'), 'rb').read()
RO, RS = (4853760, 5050368)
reg = mem[RO:RO + RS]
print('region size', hex(len(reg)))
open(os.path.join(OUT, 'region_74e000.bin'), 'wb').write(reg)

def jp_runs(buf, minlen=6):
    out = []
    i = 0
    n = len(buf) - 1
    start = None
    chars = []
    while i < n:
        cp = buf[i] | buf[i + 1] << 8
        ok = 12352 <= cp <= 12543 or 19968 <= cp <= 40959 or 12288 <= cp <= 12351 or (65280 <= cp <= 65519) or (cp in (8213, 8230, 8594, 9675, 9679, 9834))
        if ok:
            if start is None:
                start = i
            chars.append(chr(cp))
            i += 2
        else:
            if start is not None and len(chars) >= minlen:
                out.append((start, ''.join(chars)))
            start = None
            chars = []
            i += 2
    if chars and len(chars) >= minlen:
        out.append((start, ''.join(chars)))
    return out
runs = jp_runs(reg, 8)
print('JP runs >=8 in region:', len(runs))
for off, s in runs[:15]:
    print('   +%#x %s' % (off, s[:60]))
print('=== try parse_exec ===')
for cand in (0, 3072, 3104, 3136, 3140, 3152, 3160, 3164, 3168, 4096):
    try:
        P = mx.parse_exec(reg[cand:])
        names = [n for n, i, c in P['FUNCS']]
        print(f"  start+{cand:#x}: OK varc? funcs={len(names)} vmdata={len(P['VM_DATA'])} vmcode={len(P['VM_CODE'])} strt={len(P['STRT'])} idx={len(P['vIdx'])}  has_maliescenario={'maliescenario' in names}")
    except Exception as e:
        print(f'  start+{cand:#x}: FAIL {type(e).__name__} {e}')
