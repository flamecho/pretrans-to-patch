raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
path = _ptp_config.value('input_cc7068b67f')
head = open(path, 'rb').read(16)
unk1, count, unk2 = struct.unpack_from('<III', head, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
f = open(path, 'rb')

def get(i):
    o, ds, s = ents[i]
    f.seek(o)
    return f.read(s)

def show(i, showhex=True, maxshow=20000):
    b = get(i)
    print(f'##### entry {i} size={len(b)} #####')
    p = 0
    n = len(b)
    rec = 0
    while p + 3 <= n:
        if b[p] == 4:
            ln = struct.unpack_from('<H', b, p + 1)[0]
            end = p + 3 + ln
            if 1 <= ln <= 800 and end <= n and (b[end - 1] == 0):
                body = b[p + 3:end - 1]
                try:
                    t = body.decode('cp932')
                except Exception:
                    p += 1
                    continue
                rec += 1
                if rec <= maxshow:
                    print(f'  [{p:#08x}] len={ln:4d} {t!r}')
                p = end
                continue
        p += 1
    print(f'  total records = {rec}')
if __name__ == '__main__':
    for a in sys.argv[1:]:
        show(int(a))
