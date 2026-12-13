raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, glob, os, collections
sys.path.insert(0, '.')
import vm2, dis as D

def pu(x):
    return x[1] in (49, 50) and int.from_bytes(x[2], 'little')

def analyze(path):
    M = vm2.load(path)
    ins = M['ins']
    names = [vm2.stbl_str(M, a) for a, k, c in M['ftb']]

    def S(i):
        if 0 <= i < len(M['stb']):
            o = M['stb'][i]
            for oo, s in M['pool']:
                if oo == o:
                    return s
        return None
    return (M, ins, names, S)

def calls(ins, names):
    """yield (off, kind, args[list of (type,val)]) for push idx;0b pattern"""
    out = []
    for j in range(len(ins) - 1):
        off, op, opv = ins[j]
        if op not in (49, 50):
            continue
        if ins[j + 1][1] != 11:
            continue
        fidx = int.from_bytes(opv, 'little')
        if fidx >= len(names):
            continue
        if ins[j - 1][1] not in (49, 50):
            continue
        argc = int.from_bytes(ins[j - 1][2], 'little')
        out.append((off, fidx, argc, names[fidx]))
    return out
