"""Independent bounded ECMA-335 subset execution for the three changed methods."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_2f23b3a1cd')]
from empty_common import *
I4 = {32, 40, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 111, 115, 123, 125, 141}
I1 = {17, 19, 31, *range(43, 56)}
ZERO = {0, *range(2, 14), *range(21, 31), 37, 38, 42, 88, 89, 90, 107, 154, 162, 224}

def decode(body):
    decoded = {}
    pc = 0
    while pc < len(body):
        start = pc
        op = body[pc]
        pc += 1
        arg = None
        if op in I4:
            arg = int.from_bytes(body[pc:pc + 4], 'little', signed=56 <= op <= 68 or op == 32)
            pc += 4
        elif op in I1:
            arg = int.from_bytes(body[pc:pc + 1], 'little', signed=op == 31 or 43 <= op <= 55)
            pc += 1
        elif op == 34:
            arg, = struct.unpack_from('<f', body, pc)
            pc += 4
        else:
            assert op in ZERO, (hex(start), hex(op))
        decoded[start] = (op, arg, pc)
    assert pc == len(body)
    for op, arg, nxt in decoded.values():
        if 43 <= op <= 68:
            assert nxt + arg in decoded
    return decoded

def truth(value):
    return value is not None and value != 0

def run(body, signatures, fields, name, present=(True, True, True), args=(), list_present=True, device_present=True, existing=False):
    code = decode(body)
    list_name = next((k for k, v in fields.items() if '::m_mvUnityTextList' in v))
    objects = [dict(index=i) if present[i] else None for i in range(3)]
    this = {list_name: objects if list_present or existing else None}
    manager = dict(manager=True) if device_present else None
    arguments = [this, *args]
    locals_ = {}
    stack = []
    pc = 0
    maximum = 0
    events = []
    calls = []
    order = 100
    for steps in range(5000):
        op, arg, nxt = code[pc]
        pc = nxt
        if op == 0:
            pass
        elif 2 <= op <= 5:
            stack.append(arguments[op - 2])
        elif 6 <= op <= 9:
            stack.append(locals_[op - 6])
        elif 10 <= op <= 13:
            locals_[op - 10] = stack.pop()
        elif op == 17:
            stack.append(locals_[arg])
        elif op == 19:
            locals_[arg] = stack.pop()
        elif 21 <= op <= 30:
            stack.append(op - 22)
        elif op in (31, 32, 34):
            stack.append(arg)
        elif op == 37:
            stack.append(stack[-1])
        elif op == 38:
            stack.pop()
        elif op in (40, 111, 115):
            sig = signatures[arg]
            if 'GetInstance()' in sig:
                stack.append(dict(singleton=True))
            elif 'GetDevice' in sig:
                stack.pop()
                stack.append(manager)
            elif 'Get_mvUnityText' in sig:
                idx = stack.pop()
                owner = stack.pop()
                assert owner is this and 0 <= idx < 3
                stack.append(this[list_name][idx])
            elif '::SetPosition(' in sig:
                z, y, x, obj = (stack.pop(), stack.pop(), stack.pop(), stack.pop())
                events.append(dict(index=obj['index'], values=[struct.unpack('<I', struct.pack('<f', v))[0] for v in (x, y, z)]))
            elif '::UpdateDrawOrder(' in sig:
                assert stack.pop() is manager
                order += 1
                stack.append(order)
            elif '::SetSortingOrder(' in sig:
                value, obj = (stack.pop(), stack.pop())
                events.append(dict(index=obj['index'], order=value))
            elif '::CreateText(' in sig:
                direction, boolean, obj = (stack.pop(), stack.pop(), stack.pop())
                calls.append(dict(name='CreateText', direction=direction, enabled=boolean))
            elif '::SetActive(' in sig:
                enabled, idx, owner = (stack.pop(), stack.pop(), stack.pop())
                calls.append(dict(name='SetActive', index=idx, enabled=enabled))
            elif '::SetEnable(' in sig:
                enabled, obj = (stack.pop(), stack.pop())
                obj['enabled'] = enabled
            elif '::.ctor()' in sig:
                assert op == 115
                stack.append(dict(new=True))
            else:
                raise ValueError(sig)
        elif op == 42:
            assert not stack
            return dict(events=events, this=this, maxstack=maximum, calls=calls, steps=steps)
        elif 43 <= op <= 68:
            short = op if op <= 55 else op - 13
            if short == 43:
                branch = True
            elif short in (44, 45):
                branch = truth(stack.pop()) == (short == 45)
            else:
                right, left = (stack.pop(), stack.pop())
                if short >= 51:
                    left, right = (int(left) & 4294967295, int(right) & 4294967295)
                branch = {46: lambda: left == right, 47: lambda: left >= right, 48: lambda: left > right, 49: lambda: left <= right, 50: lambda: left < right, 51: lambda: left != right, 52: lambda: left >= right, 53: lambda: left > right, 54: lambda: left <= right, 55: lambda: left < right}[short]()
            if branch:
                pc = nxt + arg
        elif op in (88, 89, 90):
            right, left = (stack.pop(), stack.pop())
            stack.append({88: lambda: left + right, 89: lambda: left - right, 90: lambda: left * right}[op]())
        elif op in (107, 224):
            value = stack.pop()
            stack.append(struct.unpack('<f', struct.pack('<f', value))[0] if op == 107 else int(value) & 4294967295)
        elif op == 123:
            obj = stack.pop()
            stack.append(obj.get(arg))
        elif op == 125:
            value, obj = (stack.pop(), stack.pop())
            obj[arg] = value
        elif op == 141:
            stack.append([None] * stack.pop())
        elif op == 154:
            idx, array = (stack.pop(), stack.pop())
            stack.append(array[idx])
        elif op == 162:
            value, idx, array = (stack.pop(), stack.pop(), stack.pop())
            array[idx] = value
        else:
            raise ValueError(hex(op))
        maximum = max(maximum, len(stack))
    raise AssertionError('CLI execution limit')

def main():
    for label, row in TITLES.items():
        folder = ROOT / 'render_pair_v1' / label
        plan = json.loads((folder / 'plan.json').read_text('utf8'))
        records = json.loads((ROOT / (label + '_render_methods.json')).read_text('utf8'))
        signatures, fields = ({}, {})
        for change in plan['changes']:
            record = next((r for r in records if r['token'] == change['token']))
            old = bytes.fromhex(change['original_il'])
            for ins in record['instructions']:
                at = ins['offset']
                if ins['op'] in ('call', 'callvirt', 'newobj', 'ldfld', 'stfld'):
                    token = struct.unpack_from('<I', old, at + 1)[0]
                    (fields if ins['op'].endswith('fld') else signatures)[token] = ins['operand']
        dll = (folder / 'Assembly-CSharp.dll').read_bytes()
        meta = Metadata(dll)
        reports = []
        for change in plan['changes']:
            method = meta.method(change['token'])
            candidate = dll[method['body']:method['end']]
            assert candidate.hex() == change['modified_il']
            old = bytes.fromhex(change['original_il'])
            name = method['name']
            maximum = 0
            cases = 0
            if name == 'CreateText':
                for first in (False, True):
                    for second in (False, True):
                        for direction in (0, 1, 2):
                            a = run(old, signatures, fields, name, args=(first, second, direction), list_present=False)
                            b = run(candidate, signatures, fields, name, args=(first, second, direction), list_present=False)
                            assert a['calls'] == b['calls'] and len(b['calls']) == 6
                            offx = next((k for k, v in fields.items() if 'mvUnityText::m_OffsetX' in v))
                            offy = next((k for k, v in fields.items() if 'mvUnityText::m_OffsetY' in v))
                            listkey = next((k for k, v in fields.items() if '::m_mvUnityTextList' in v))
                            for i in range(3):
                                aa = a['this'][listkey][i]
                                bb = b['this'][listkey][i]
                                if i == 2:
                                    assert aa[offx] == aa[offy] == -1 and bb[offx] == bb[offy] == 0
                                    aa[offx] = aa[offy] = 0
                                assert aa == bb
                            assert a['this'] == b['this']
                            maximum = max(maximum, b['maxstack'])
                            cases += 1
                assert run(candidate, signatures, fields, name, args=(True, True, 0), existing=True)['calls'] == []
            else:
                for mask in range(8):
                    present = tuple((bool(mask & 1 << i) for i in range(3)))
                    for xy in [(0.0, 0.0), (-127.5, 4096.25)]:
                        args = xy if name == 'SetPosition' else ()
                        b = run(candidate, signatures, fields, name, present, args)
                        if name == 'SetPosition':
                            assert [e['index'] for e in b['events']] == [i for i in range(3) if present[i]]
                            for event in b['events']:
                                assert event['values'][:2] == [struct.unpack('<I', struct.pack('<f', v))[0] for v in xy]
                                assert event['values'][2] == 981467136 + event['index']
                        else:
                            assert [e['index'] for e in b['events']] == [i for i in [1, 2, 0] if present[i]]
                            assert [e['order'] for e in b['events']] == list(range(101, 101 + sum(present)))
                        maximum = max(maximum, b['maxstack'])
                        cases += 1
                empty = run(candidate, signatures, fields, name, args=(1, 2) if name == 'SetPosition' else (), list_present=False, device_present=False)
                assert not empty['events']
            declared = struct.unpack_from('<H', dll, method['header'] + 2)[0]
            assert maximum <= declared
            reports.append(dict(method=name, token=change['token'], cases=cases, observed_maxstack=maximum, declared_maxstack=declared, all_branch_targets_instruction_boundaries=True, managed_expected_semantics_match_arm_cpu=True))
        save(folder / 'isolated-il.json', dict(status='PASS_INDEPENDENT_CLI_SUBSET_EXECUTION', label=label, methods=reports, runtime_tested=False, full_dotnet_verifier=False))
        log(label.upper() + ' 三方法独立CLI字节解码和语义执行通过，分支/最大栈/两种字效开关及三方向通过，与ARM三层位置和排序预期一致。')
if __name__ == '__main__':
    main()
