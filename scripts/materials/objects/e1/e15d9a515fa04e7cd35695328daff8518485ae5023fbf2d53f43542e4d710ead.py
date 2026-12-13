"""dump.py <cell0> <cell1> [per]  -> ASCII 点阵"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, numpy as np
A = np.load('atlas_final.npy')
H, W = A.shape
CW, CH = (8, 8)
COLS = W // CW

def cell(i):
    r, c = divmod(i, COLS)
    return A[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]

def art(m):
    s = []
    for row in m:
        s.append(''.join(('#' if v >= 128 else '+' if v >= 48 else '.' for v in row)))
    return s
if __name__ == '__main__':
    a = int(sys.argv[1])
    b = int(sys.argv[2])
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 16
    idx = list(range(a, b + 1))
    for k in range(0, len(idx), per):
        grp = idx[k:k + per]
        arts = [art(cell(i)) for i in grp]
        print('cells %d..%d' % (grp[0], grp[-1]))
        for r in range(8):
            print(' '.join((x[r] for x in arts)))
        print()
