raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_5a0f09125b'), 'rb').read()
import struct
n = len(b) // 2
vv = struct.unpack_from('<%dH' % n, b, 0)

def dec(v):
    if v == 0:
        return '␀'
    if 33088 <= v <= 40956:
        try:
            return bytes([v >> 8, v & 255]).decode('cp932')
        except:
            return f'[{v:04x}]'
    if 57344 <= v <= 63743:
        return f'⟨{v - 57344:x}⟩'
    if 32 <= v < 127:
        return chr(v)
    return f'?{v:04x}?'
for start in (920, 1770, 2000, 3000):
    seg = ''.join((dec(v) for v in vv[start:start + 60]))
    print(f'--- u16[{start}:+60]:')
    print('   ', seg[:120])
