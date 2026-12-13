"""op 直方图：按 [u16 arg][u16 op] 在偶地址上统计"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, sys
P = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_825c577f1c')
D = bytes((b ^ 255 for b in open(P, 'rb').read()))
KNOWN = {26214, 21845, 21846, 13107, 8738, 17476, 32768, 36864, 40960, 42240, 4369, 30583}
c = collections.Counter()
for p in range(0, len(D) - 4, 2):
    op = struct.unpack_from('<H', D, p + 2)[0]
    if op in KNOWN:
        c[op] += 1
for op, n in c.most_common():
    print('op %04x : %d' % (op, n))
print('--- 代码区 0x80..0x18000 的 op 分布 ---')
c2 = collections.Counter()
for p in range(128, 98304 - 4, 2):
    op = struct.unpack_from('<H', D, p + 2)[0]
    if op in KNOWN:
        c2[op] += 1
for op, n in c2.most_common():
    print('op %04x : %d' % (op, n))
