raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_6291299935'))
from cpk import CPK
cpk = CPK(_ptp_config.value('input_d33f35d41b'))
for e in cpk.entries:
    if (e.get('name') or '') == 'ar999_0000.bin':
        data = cpk.raw(e)
        open(_ptp_config.value('input_32210ae10b'), 'wb').write(data)
        print('extracted ar999_0000.bin size', len(data))
        print('head 64B:', data[:64].hex())
        print('magic:', data[:4])
        if data[:4] == b'MARC':
            cnt = struct.unpack_from('<I', data, 4)[0]
            print('MARC count', cnt)
            o = 8
            entries = []
            for i in range(min(cnt, 80)):
                off = struct.unpack_from('<I', data, o)[0]
                sz = struct.unpack_from('<I', data, o + 4)[0]
                entries.append((off, sz))
                o += 8
            for i, (off, sz) in enumerate(entries[:20]):
                print(f'  e{i}: off={off:#x} sz={sz:#x}')
        break
