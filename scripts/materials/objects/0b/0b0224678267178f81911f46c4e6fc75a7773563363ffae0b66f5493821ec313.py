"""探针：sc.cpk 全条目 u16 码流统计（控制码 / 表外码 / 记录数）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, collections
sys.path.insert(0, 'tools')
sys.path.insert(0, _ptp_config.value('input_2e648c8d04'))
import cpk_v1, extract as B

def ents():
    c = cpk_v1.CPK(_ptp_config.value('input_7e3ec34353'))
    return (sorted(c.entries, key=lambda e: e['id']), c)

def main():
    E, c = ents()
    f = open(_ptp_config.value('input_7e3ec34353'), 'rb')
    ctrl = collections.Counter()
    unk = collections.Counter()
    recs = 0
    lines = 0
    chars = 0
    for e in E:
        f.seek(e['offset'])
        b = f.read(e['FileSize'])
        n = len(b) // 2
        v = struct.unpack_from('<%dH' % n, b, 0)
        starts = [i for i, x in enumerate(v) if x == 65520]
        recs += len(starts)
        for ri, a in enumerate(starts):
            end = starts[ri + 1] if ri + 1 < len(starts) else n
            seg = v[a:end]
            if 65535 not in seg:
                continue
            j = seg.index(65535)
            for x in seg[:j]:
                if x >= 61440:
                    ctrl[x] += 1
            body = 0
            for x in seg[j + 1:]:
                if x == 65531:
                    break
                if x >= 61440:
                    ctrl[x] += 1
                    continue
                ch = B.decode(x)
                if ch is None:
                    unk[x] += 1
                elif ch:
                    body += 1
                    chars += 1
            if body:
                lines += 1
    print('entries', len(E), 'recs', recs, 'lines', lines, 'chars', chars)
    print('CTRL', [(hex(k), v) for k, v in ctrl.most_common(30)])
    print('UNK n', len(unk), 'top', [(hex(k), v) for k, v in unk.most_common(40)])
    lo = [(k, v) for k, v in unk.items() if k < 3572]
    print('UNK <0x0DF4', len(lo), [(hex(k), v) for k, v in sorted(lo, key=lambda x: -x[1])[:20]])
main()
