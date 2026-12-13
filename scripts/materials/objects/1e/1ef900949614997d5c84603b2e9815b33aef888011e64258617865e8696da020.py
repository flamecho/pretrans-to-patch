raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
exec(open(_ptp_config.value('input_0d456850f2')).read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR(_ptp_config.value('input_341616f120'))
A = bytes.fromhex('1ec70947741b')
B = bytes.fromhex('1e8b0524221ec7094774')
nA = nB = 0
va = []
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    st = 0
    while True:
        j = dd.find(A, st)
        if j < 0:
            break
        nA += 1
        if len(va) < 6:
            va.append((i, j))
        st = j + 1
    nB += dd.count(B)
print('1e744709c7 followed by 0x1b :', nA)
print('newmsg+1e744709c7 (normal)  :', nB)
for i, j in va:
    dd = c.data(i)
    print(f'  entry {i} @0x{j:x}: {dd[j:j + 10].hex()}')
