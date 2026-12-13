raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from inspect_native import FLAT, TEXT_SIZE, assembly
from project import *

def main():
    wanted = {int(v, 0) for v in sys.argv[1:] if v != '--brief'}
    rows = []
    for at in range(0, TEXT_SIZE, 4):
        word = struct.unpack_from('<I', FLAT, at)[0]
        if word & 2080374784 != 335544320:
            continue
        imm = word & 67108863
        target = at + (imm - (1 << 26) if imm & 1 << 25 else imm) * 4
        if target in wanted:
            rows.append({'target': hex(target), 'at': hex(at), **({} if '--brief' in sys.argv else {'code': assembly(max(0, at - 32), 76)})})
    print(json.dumps(rows, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
