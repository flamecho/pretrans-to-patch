raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_fa7af8f368'), 'rb').read()
print('bytes at 0x71c8:', d[29128:29136].hex())
print('bytes at tail 0x13d30..0x13d40:', d[81200:81216].hex())
for START in (11848, 11856):
    n = 81216 - START
    trace = []
    p = START
    bad = 0
    ops = {}
    while p + 8 <= 81216:
        arg1 = struct.unpack_from('<I', d, p)[0]
        op = d[p + 4]
        a0 = d[p + 5]
        a2 = d[p + 6]
        a3 = d[p + 7]
        ops[op] = ops.get(op, 0) + 1
        if op == 4 and (arg1 >= 470 or a3 >= 470):
            bad += 1
        p += 8
    N = (81216 - START) // 8
    sane = sum((v for k, v in ops.items() if k in (0, 1, 2, 3, 4, 5, 6, 7, 19, 20, 30, 32, 60)))
    print(f'START={START:#x}: N={N} rem={81216 - START - 8 * N} badDLOAD={bad} sane_ops={sane}/{sum(ops.values())} hist={ {hex(k): v for k, v in sorted(ops.items())}}')
