raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
exec(open(_ptp_config.value('input_e54ae7c38a')).read().replace("if __name__ == '__main__':\n    main()", ''))
PAT = bytes.fromhex('1ec50e87f2')
c = CDAR(_ptp_config.value('input_180d7d5113'))
tot = 0
examples = []
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    st = 0
    cnt = 0
    while True:
        j = dd.find(PAT, st)
        if j < 0:
            break
        cnt += 1
        st = j + 1
        if len(examples) < 8:
            ins = walk_safe(dd)
            ctx = []
            for k in range(len(ins)):
                o, op, v, t = ins[k]
                if o <= j < o + (3 + len(t) if t else 5) + 8:
                    pass
            examples.append((i, j))
    if cnt:
        tot += cnt
print('occurrences of 1e f2870ec5:', tot)
for i, j in examples:
    print(f'  entry {i} @0x{j:x}')
