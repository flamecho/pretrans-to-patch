"""Audit actual script calls to native frame-size/style and novel-mode setters."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
from pathlib import Path
import struct
from adapters.stcm_layout import layout
import native_context as native
HERE = Path(__file__).resolve().parent

def main():
    funcs = {633488: 'ordinary_position', 633664: 'ordinary_size', 633840: 'ordinary_style', 648032: 'novel_enable', 648144: 'novel_disable', 648176: 'novel_clear'}
    opcodes = {(r['field'] - 4383104) // 8: funcs[r['resolved']] for r in native.RELOCATIONS if r['resolved'] in funcs}
    rows = []
    counts = Counter()
    for path in (HERE / 'original_members/GAME/script').iterdir():
        blob = path.read_bytes()
        if not blob.startswith(b'STCM2L'):
            continue
        commands, _ = layout(blob, 1)
        for off, (op, nargs, size) in commands.items():
            if op not in opcodes:
                continue
            args = []
            for i in range(nargs):
                a, b, c = struct.unpack_from('<III', blob, off + 12 + i * 12)
                if off + 12 + nargs * 12 <= a < off + size and struct.unpack_from('<IIII', blob, a) == (0, 1, 1, 4):
                    args.append(struct.unpack_from('<i', blob, a + 16)[0])
                else:
                    args.append([hex(a), hex(b), hex(c)])
            row = {'file': 'script/' + path.name, 'command': off, 'opcode': hex(op), 'kind': opcodes[op], 'args': args}
            rows.append(row)
            counts[opcodes[op] + ' ' + json.dumps(args, ensure_ascii=False)] += 1
    result = {'opcodes': {hex(k): v for k, v in opcodes.items()}, 'variants': dict(counts), 'calls': rows, 'runtime_tested': False}
    (HERE / 'reports/script_geometry_modes.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps({'opcodes': result['opcodes'], 'variants': result['variants']}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
