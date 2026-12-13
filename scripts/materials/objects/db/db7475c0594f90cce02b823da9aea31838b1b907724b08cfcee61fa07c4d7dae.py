# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Constrained text sequence paths in SEEN0052's AI preparation subroutine."""
import struct, collections
PRECEDENCE = {61: 1, 60: 2, 40: 3, 41: 3, 42: 3, 43: 3, 44: 3, 45: 3, 0: 4, 1: 4, 2: 5, 3: 5, 4: 5}

def expression(data, pos=0, minimum=0):
    if data[pos] == 40:
        lhs, pos = expression(data, pos + 1)
        assert data[pos] == 41
        pos += 1
    elif data[pos:pos + 2] == b'$\xff':
        lhs = ('n', struct.unpack_from('<i', data, pos + 2)[0])
        pos += 6
    elif data[pos] == 36:
        typ = data[pos + 1]
        pos += 2
        if data[pos:pos + 1] == b'[':
            idx, pos = expression(data, pos + 1)
            assert data[pos] == 93
            pos += 1
            lhs = ('v', typ, idx)
        else:
            lhs = ('v', typ, ('n', 0))
    elif data[pos:pos + 2] == b'\\\x01':
        lhs, pos = expression(data, pos + 2, 6)
        lhs = ('neg', lhs)
    else:
        raise ValueError(('expression', data.hex(), pos))
    while pos + 1 < len(data) and data[pos] == 92 and (data[pos + 1] in PRECEDENCE):
        op = data[pos + 1]
        prec = PRECEDENCE[op]
        if prec < minimum:
            break
        rhs, pos = expression(data, pos + 2, prec + 1)
        lhs = ('op', op, lhs, rhs)
    return (lhs, pos)

def concrete(value):
    return isinstance(value, (int, bool))

def calculate(ast, values):
    kind = ast[0]
    if kind == 'n':
        return ast[1]
    if kind == 'v':
        idx = calculate(ast[2], values)
        return values.get((ast[1], idx), ('unknown', ast[1], idx)) if concrete(idx) else ('indirect', ast[1], idx)
    if kind == 'neg':
        v = calculate(ast[1], values)
        return -v if concrete(v) else ('neg', v)
    op = ast[1]
    a = calculate(ast[2], values)
    b = calculate(ast[3], values)
    if not concrete(a) or not concrete(b):
        return ('op', op, a, b)
    return {0: lambda: a + b, 1: lambda: a - b, 2: lambda: a * b, 3: lambda: int(a / b), 4: lambda: a % b, 40: lambda: a == b, 41: lambda: a != b, 42: lambda: a <= b, 43: lambda: a < b, 44: lambda: a >= b, 45: lambda: a > b, 60: lambda: bool(a and b), 61: lambda: bool(a or b)}[op]()

def sequences(records):
    index = {r[0]: i for i, r in enumerate(records)}
    start = index[5025]
    pending = [(start, {}, {}, 0)]
    results = set()
    visits = 0
    seen = set()
    while pending:
        pc, values, pred, steps = pending.pop()
        while True:
            state = (pc, tuple(sorted(((key, value) for key, value in values.items() if concrete(value) and (key[0] == 200 or key == (5, 1012) or (key[0] == 5 and 1058 <= key[1] < 1090))))))
            if state in seen:
                break
            seen.add(state)
            visits += 1
            steps += 1
            assert steps < 500 and visits < 100000, ('AI path limit', steps, visits)
            at, end, k, v, raw = records[pc]
            pc += 1
            if k in ('meta', 'entry', 'comma'):
                continue
            if k == 'expr':
                lhs, p = expression(v)
                assert lhs[0] == 'v' and v[p] == 92
                op = v[p + 1]
                rhs, p = expression(v, p + 2)
                assert p == len(v)
                key = (lhs[1], calculate(lhs[2], values))
                value = calculate(rhs, values)
                if op != 30:
                    old = calculate(lhs, values)
                    value = calculate(('op', op - 20, ('n', old), ('n', value)), {}) if concrete(old) and concrete(value) else ('aug', op, old, value)
                if concrete(key[1]):
                    values[key] = value
                continue
            if k == 'gotoif':
                ast, p = expression(raw, 8)
                assert p == len(raw) - 4
                cond = calculate(ast, values)
                target = index[struct.unpack_from('<I', raw, p)[0]]
                inverse = v[2] in (2, 7)
                if concrete(cond):
                    if bool(cond) != inverse:
                        pc = target
                else:
                    pending.append((target, dict(values), {}, steps))
                continue
            if k == 'goto':
                target = struct.unpack_from('<I', raw, 8)[0]
                if v[2] == 5:
                    assert target == 9722
                    values[5, 1009] = ('card_choice', at)
                else:
                    assert v[2] == 0
                    pc = index[target]
                continue
            if k == 'func':
                sig = tuple(v[:4])
                params = [p.lstrip(b',') for p in v[4].get('params', [])]
                if sig == (0, 1, 10, 0):
                    count = values[5, 1060]
                    assert concrete(count)
                    seq = tuple((values[5, 1062 + i] for i in range(count)))
                    tail = tuple((values.get((5, n)) for n in (1058, 1059)))
                    assert all((concrete(x) for x in seq)), seq
                    ends = [x for x in tail if concrete(x)]
                    if ends:
                        for ending in ends:
                            results.add(seq + (ending,))
                    else:
                        results.add(seq)
                    break
                if sig[:3] == (1, 4, 1000):
                    bounds = [calculate(expression(p)[0], values) for p in params]
                    if not all((concrete(x) for x in bounds)):
                        values[200, 0] = ('random_card', at, tuple(bounds))
                        continue
                    low, high = (0, bounds[0]) if len(bounds) == 1 else bounds
                    for result in range(low + 1, high):
                        child = dict(values)
                        child[200, 0] = result
                        pending.append((pc, child, dict(pred), steps))
                    values[200, 0] = low
                elif sig[:3] == (1, 4, 1002):
                    ast, p = expression(params[0])
                    value = calculate(ast, values)
                    values[200, 0] = abs(value) if concrete(value) else ('abs', value)
                else:
                    raise ValueError(('AI opcode', hex(at), sig))
                continue
            raise ValueError(('AI element', hex(at), k))
    return (sorted(results), visits)
