"""Read-only title bytecode view with typed arguments and literal ownership."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *

def main():
    relative, lo = (sys.argv[1], int(sys.argv[2], 0))
    hi = lo + (int(sys.argv[3], 0) if len(sys.argv) > 3 else 1536)
    path = WORK / 'source' / relative
    raw = path.read_bytes()
    commands, refs = typed.layout(raw)
    records = legacy.parse_stcm_commands(path)
    by_offset = {r[0]: r for r in records}
    for at, (op, n, size) in commands.items():
        if not lo <= at < hi:
            continue
        args = [struct.unpack_from('<3I', raw, p) for p in range(at + 12, at + 12 + n * 12, 12)]
        text = f'{at:06x}: op={op:x} n={n} size={size:x} args=' + str([[f'{v:x}' for v in arg] for arg in args])
        literals = by_offset[at][4]
        if literals:
            text += ' str=' + repr([(hex(field), value) for field, value in literals])
        print(text)
        if '--values' in sys.argv:
            for index, arg in enumerate(args):
                p = arg[0]
                if 0 < p < len(raw) - 20:
                    print(' ', index, hex(p), [hex(v) for v in struct.unpack_from('<5I', raw, p)])
if __name__ == '__main__':
    main()
