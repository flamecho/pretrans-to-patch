"""デス・コネクション ポータブル —— 结构探查（UNI2 / STCM2L）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, re, collections
SRC = _ptp_config.value('input_b6596f4648')
FAT, BASE, PREFIX = (2048, 2048, 12288)
d = open(SRC, 'rb').read()

def load():
    n = struct.unpack_from('<I', d, 8)[0]
    ents = []
    for i in range(n):
        fid, sc, scl, sb = struct.unpack_from('<IIII', d, FAT + 16 * i)
        if sb:
            ents.append((fid, BASE + sc * 2048, sb))
    starts = sorted((e[1] for e in ents)) + [len(d)]

    def fend(fs):
        return next((s for s in starts if s > fs)) + PREFIX
    return [(fid, fs, fend(fs)) for fid, fs, sb in ents]

def file_ops(fs, fe):
    if d[fs + PREFIX:fs + PREFIX + 6] not in (b'STCM2L', b'STCM2 '):
        return []
    c = d.find(b'CODE_START_\x00', fs + PREFIX, fe)
    if c < 0:
        return []
    i, out = (c + 24, [])
    while i + 4 <= fe:
        bs = struct.unpack_from('<I', d, i)[0]
        if bs == 0 or bs % 4 or i + bs > fe:
            break
        out.append(d[i + 4:i + bs])
        i += bs
    return out

def rec_of(pay):
    n = len(pay)
    if n < 28:
        return None
    if pay[n - 12:n - 8] != b'\x00\x00\x00\x00' and pay[n - 12:n - 8] != b'\x01\x00\x00\x00':
        return None
    cmd, flag = struct.unpack_from('<II', pay, n - 8)
    for k in range(12, min(n - 16, 208), 4):
        if pay[k:k + 4] != b'\x00\x00\x00\x00':
            continue
        nn, one, L = struct.unpack_from('<III', pay, k + 4)
        if one != 1 or L < 4 or L > 8192 or L % 4 or (nn != L // 4):
            continue
        if k + 16 + L != n - 12:
            continue
        raw = pay[k + 16:n - 12].rstrip(b'\x00')
        while raw and raw[-1] < 32:
            raw = raw[:-1]
        if not raw or any((b < 32 for b in raw)):
            return None
        if any((b >= 253 for b in raw)):
            return None
        try:
            s = raw.decode('cp932')
        except Exception:
            return None
        if not s or '�' in s or any((ord(c) < 32 for c in s)):
            return None
        return (k, s, cmd, flag)
    return None

def main():
    files = load()
    print('files', len(files))
    ok, ops_tot, rec_tot = (0, 0, 0)
    st = collections.Counter()
    samples = collections.defaultdict(list)
    for fid, fs, fe in files:
        O = file_ops(fs, fe)
        if O:
            ok += 1
        ops_tot += len(O)
        for pay in O:
            r = rec_of(pay)
            if r:
                rec_tot += 1
                k, s, cmd, fl = r
                st[k, cmd, fl] += 1
                if len(samples[k, cmd, fl]) < 3:
                    samples[k, cmd, fl].append(s[:40])
    print('script files', ok, 'ops', ops_tot, 'recs', rec_tot)
    print('top (k,cmd,flag):')
    for key, cnt in st.most_common(30):
        print('  %-16s %6d  %s' % (key, cnt, samples[key]))
if __name__ == '__main__':
    main()
