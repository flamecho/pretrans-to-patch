raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, sys, collections, importlib.util, struct
spec = importlib.util.spec_from_file_location('mx', _ptp_config.value('input_31fcc7e4ed'))
mx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mx)
D3 = _ptp_config.value('input_3162d8f68a')
reg = open(os.path.join(D3, 'region_74e000.bin'), 'rb').read()
SCRIPT = reg[3160:]
P = mx.parse_exec(SCRIPT)
msgs, gs = mx.walk_script(P)
print('messages', len(msgs), 'string-table entries', len(P['vIdx']))
sub = collections.Counter()
for m in msgs:
    i = 0
    while i < len(m) - 1:
        if ord(m[i]) == 7:
            sub[ord(m[i + 1])] += 1
            i += 2
        else:
            i += 1
print('0x07 subcodes:', sorted(((hex(k), v) for k, v in sub.items())))
print('=== last 15 decoded ===')
outs = []
for m in msgs:
    t = mx.decode_text(m)
    outs.append(t)
ne = [t for t in outs if t]
print('non-empty lines:', len(ne))
for t in ne[-15:]:
    print('   ', t[:90])
OUTFILE = _ptp_config.value('input_8782f00180')
with open(OUTFILE, 'w', encoding='utf-8-sig', newline='\n') as f:
    for t in ne:
        f.write(t + '\n')
print('wrote', OUTFILE, os.path.getsize(OUTFILE), 'bytes')
