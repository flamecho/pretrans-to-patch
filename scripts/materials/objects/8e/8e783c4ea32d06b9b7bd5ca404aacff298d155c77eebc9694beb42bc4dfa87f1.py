raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, re
path = _ptp_config.value('input_981f882b40')
head = open(path, 'rb').read(16)
unk1, count, unk2 = struct.unpack_from('<III', head, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
f = open(path, 'rb')
JP = re.compile('[ぁ-んァ-ヶ一-龠ー、。「」『』？！…‥・]')

def scan(i, minrun=8, show=40, maxbytes=None):
    o, ds, s = ents[i]
    f.seek(o)
    blob = f.read(s if maxbytes is None else min(s, maxbytes))
    n = len(blob)
    runs = []
    j = 0
    while j < n:
        if blob[j] >= 129:
            k = j
            while k < n and blob[k] >= 129:
                k += 1
            if k - j >= minrun:
                runs.append((j, blob[j:k]))
            j = k
        else:
            j += 1
    print(f'=== entry {i} size={s} : {len(runs)} runs ===')
    good = 0
    for off, b in runs:
        try:
            t = b.decode('cp932')
        except Exception:
            continue
        if len(JP.findall(t)) >= 4:
            good += 1
            if good <= show:
                print(f'  @{off:#08x}: {t[:120]}')
    print(f'  ... total text-runs={good}')
if __name__ == '__main__':
    args = sys.argv[1:]
    maxb = None
    if args and args[0].startswith('--max='):
        maxb = int(args[0].split('=')[1])
        args = args[1:]
    for a in args:
        scan(int(a), maxbytes=maxb)
