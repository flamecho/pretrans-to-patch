raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, sys
files = sorted(glob.glob(_ptp_config.value('input_bedeba6c9e')))
target = sys.argv[1] if len(sys.argv) > 1 else files[0]
data = open(target, 'rb').read()
print('file', target, 'size', len(data))
i = data.find(b'\x07\x18')
print('first 07 18 at', i)
seg = data[i:i + 200]
print('hex:', seg.hex())
j = i + 3
buf = bytearray()
while j < len(data) and data[j] not in (0, 255):
    buf.append(data[j])
    j += 1
print('text buf len', len(buf))
print('cp932 decode:', buf.decode('cp932', errors='replace'))
print('buf hex:', bytes(buf).hex())
