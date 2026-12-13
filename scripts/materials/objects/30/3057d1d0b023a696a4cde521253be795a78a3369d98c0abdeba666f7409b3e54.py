"""Conservative interprocedural BODY counts along native branches up to D3."""
from collections import deque
from functools import lru_cache
import json
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from stcm2l_jewelic import layout, u

def audit(data):
    commands, refs = layout(data)
    exports = [u(data, p + 36) for p in range(u(data, 32), u(data, 32) + u(data, 36) * 40, 40)]
    high = 0
    overflow = []
    seen_calls = set()

    @lru_cache(maxsize=None)
    def function(start, incoming):
        nonlocal high
        assert (start, incoming) not in seen_calls, ('recursive', hex(start), incoming)
        seen_calls.add((start, incoming))
        pending = deque([(start, incoming)])
        visited = set()
        returns = set()
        while pending:
            at, count = pending.popleft()
            if (at, count) in visited:
                continue
            visited.add((at, count))
            high = max(high, count)
            if count >= 20:
                overflow.append((hex(at), count))
                continue
            ic, op, np, size = commands[at]
            if not ic and op == 0:
                returns.add(count)
                continue
            if not ic and op == 210:
                count += 1
            elif not ic and op == 211:
                count = 0
            if not ic and op == 1:
                assert u(data, at + 16) == 4294967105
                pending.append((u(data, at + 20), count))
                continue
            if not ic and op == 5:
                assert u(data, at + 16 + 12 * (np - 1)) == 4294967105
                pending.append((u(data, at + 20 + 12 * (np - 1)), count))
            if ic:
                counts = function(op, count)
            else:
                counts = (count,)
            following = at + size
            if following in commands:
                pending.extend(((following, n) for n in counts))
        seen_calls.remove((start, incoming))
        return frozenset(returns)
    for start in exports:
        function(start, 0)
    return dict(max_conservative_body_calls=high, capped_paths=overflow[:20], functions_states=function.cache_info().currsize)

def main():
    result = []
    for path in (WORK / 'original/members/script').iterdir():
        rebuilt = WORK / 'build/members/script' / path.name
        if not rebuilt.exists():
            continue
        old = audit(path.read_bytes())
        new = audit(rebuilt.read_bytes())
        result.append(dict(member='script/' + path.name, original=old, rebuilt=new))
        if new['max_conservative_body_calls'] > max(3, old['max_conservative_body_calls']):
            print('GROWTH', path.name, old, new, flush=True)
    (WORK / 'reports/page_path_audit.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('Checked', len(result), 'scripts', flush=True)
if __name__ == '__main__':
    main()
