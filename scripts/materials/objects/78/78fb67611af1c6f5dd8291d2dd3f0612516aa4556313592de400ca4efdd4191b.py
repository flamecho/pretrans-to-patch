"""完整性：统计 21 03 候选的拒绝原因，确认无系统性漏检。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_808f511ac1'), 'rb').read()
N = len(d)
reason = collections.Counter()
kept = 0
for p in range(656, N - 12):
    ts = p + 2
    if d[ts - 10:ts - 8] != b'!\x03':
        continue
    n = struct.unpack('<H', d[ts - 2:ts])[0]
    if not 1 <= n <= 600:
        reason['len_range'] += 1
        continue
    if ts + 2 * n + 2 > N:
        reason['eof'] += 1
        continue
    if d[ts + 2 * n:ts + 2 * n + 2] != b'\x00\x00':
        reason['no_term'] += 1
        continue
    try:
        s = d[ts:ts + 2 * n].decode('utf-16le')
    except Exception:
        reason['decode'] += 1
        continue
    bad = [c for c in s if ord(c) < 32 and c != '\n' or 57344 <= ord(c) <= 63743]
    if bad:
        reason['badchar:' + hex(ord(bad[0]))] += 1
        continue
    kept += 1
print('kept', kept)
print(reason.most_common(10))
