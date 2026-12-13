"""Split text only within one proven native consumer or straight BODY run."""
from collections import Counter
import json
from inventory_text import WORK, REPORT, fields, layout, u

def scalar(data, owner, index):
    at = u(data, owner + 12 + 12 * index)
    if at < 1073741824 and at + 20 <= len(data) and ((u(data, at), u(data, at + 4), u(data, at + 8)) == (0, 1, 1)):
        value = u(data, at + 16)
        return value if value < 2147483648 else value - (1 << 32)

def pages(data):
    commands, refs = layout(data, u(data, 40))
    entries = {u(data, p) for p in refs if u(data, p) in commands}
    pending = []
    output = []
    mode = 0

    def flush():
        if pending:
            output.append({'kind': 'body_run', 'mode': mode, 'slots': list(pending)})
            pending.clear()
    for owner, (op, n, size) in commands.items():
        slots = {i: (p, s) for i, p, s in fields(data, owner, n)}
        if owner in entries:
            flush()
        if op == 1210 and n == 1 and (0 in slots):
            pending.append((owner, 0, *slots[0]))
            continue
        flush()
        if op == 1244:
            v = scalar(data, owner, 0)
            mode = 9 if v == 4 else 0
        elif op == 1434:
            mode = 9
        elif op == 1435:
            mode = 0
        if op == 1223 and n == 4 and all((i in slots for i in (1, 2, 3))):
            output.append({'kind': 'triple', 'mode': mode, 'slots': [(owner, i, *slots[i]) for i in (1, 2, 3)]})
        elif n == 8 and 4096 <= op < 1073741824 and all((i in slots for i in (1, 2, 3, 5, 6, 7))):
            for indexes in ((1, 2, 3), (5, 6, 7)):
                output.append({'kind': 'dual_triple', 'mode': mode, 'slots': [(owner, i, *slots[i]) for i in indexes]})
    flush()
    return output
if __name__ == '__main__':
    rows = []
    counts = Counter()
    unknown = []
    for archive in ('GAME_01.cpk', 'GAME_02.cpk'):
        base = WORK / 'baseline/members' / archive
        for path in base.rglob('*'):
            if not path.is_file():
                continue
            data = path.read_bytes()
            if not data.startswith(b'STCM2L'):
                continue
            for page in pages(data):
                row = {'archive': archive, 'member': path.relative_to(base).as_posix(), **page}
                rows.append(row)
                counts[page['kind'], page['mode'], len(page['slots'])] += 1
                if len(page['slots']) > 3 and page['mode'] != 9:
                    unknown.append(row)
    (REPORT / '安全正文分组.json').write_text(json.dumps(rows, ensure_ascii=False), 'utf-8')
    (REPORT / '普通模式多行核对.json').write_text(json.dumps(unknown, ensure_ascii=False, indent=2), 'utf-8')
    print(counts, 'unknown_long', len(unknown), flush=True)
