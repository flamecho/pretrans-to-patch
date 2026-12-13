"""Trace which VM string-load instructions feed confirmed visible arguments."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from collections import defaultdict, Counter
from pathlib import Path
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
sys.path.insert(0, _ptp_config.value('input_427fc2d5e9'))
import mysteria_pc_text as P
from intake_grimmdc import save

def trace(p):
    funcs = {row[1]: row for row in p['functions']}
    code = p['vm_code']
    stack = []
    bounds = sorted({row[3] for row in p['functions'] if row[3]}) + [len(code)]
    argcounts = {}
    for name, fid, res, start in p['functions']:
        if not start:
            continue
        stop = next((offset for offset in bounds if offset > start))
        returns = [arg // 4 for pc, op, arg, size in P.instructions(code[start:stop]) if op == 51]
        if returns:
            argcounts[fid] = returns[-1]
    display = defaultdict(set)
    function = ''
    function_at = {row[3]: row[0] for row in p['functions'] if row[3]}
    for pc, op, arg, size in P.instructions(code):
        if pc in function_at:
            function = function_at[pc]
            stack.clear()
        if op in (8, 13, 17):
            stack.append(('int', arg, pc))
        elif op == 15:
            stack.append(('int', 0, pc))
        elif op in (9, 10, 12):
            stack.append(('str', arg, pc))
        elif op == 6:
            if stack:
                stack[-1] = ('unknown', stack[-1][1], stack[-1][2])
        elif op in (7, 14):
            if stack:
                stack.pop()
        elif op in (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 39, 40):
            if len(stack) >= 2:
                right = stack.pop()
                left = stack.pop()
                operations = {20: lambda a, b: a + b, 21: lambda a, b: a - b, 22: lambda a, b: a * b, 26: lambda a, b: a | b, 25: lambda a, b: a & b, 27: lambda a, b: a ^ b, 39: lambda a, b: a << b, 40: lambda a, b: a >> b}
                if left[0] == right[0] == 'int' and op in operations:
                    value = operations[op](left[1], right[1]) & 4294967295
                    stack.append(('int', value, pc))
                else:
                    stack.append(('unknown', None, pc))
        if op in (3, 4, 45):
            assert arg in funcs, (pc, arg)
            name, fid, res, offset = funcs[arg]
            argc = code[pc + size - 1] if op in (3, 4) else argcounts.get(arg, 0)
            args = stack[-argc:] if argc else []
            if name == 'MALIE_NAME':
                for kind, value, source_pc in args:
                    if kind == 'str':
                        display[value].add(source_pc)
            elif name == 'tag':
                for kind, value, source_pc in args:
                    if kind == 'str' and '<chapter name=' in P.vm_string(p, value):
                        display[value].add(source_pc)
            elif name == 'FrameLayer_SendMessage' and function == 'maliescenario':
                if len(args) >= 3 and args[2][:2] == ('int', 116) and (args[0][0] == 'str'):
                    display[args[0][1]].add(args[0][2])
            if argc and len(stack) >= argc:
                del stack[-argc:]
            stack.append(('unknown', None, pc))
        if op in (50, 51):
            stack.clear()
    return display

def main():
    report = next((p.parent for p in ROOT.rglob('full-patch-font-verification.json') if p.is_file()))
    parsed = P.parse_exec((WORK / 'original-full-exec.dat').read_bytes())
    display = trace(parsed)
    full_refs = {row['offset']: row for row in json.loads((report / 'full-script-vm-string-references.json').read_text('utf8'))}
    candidates = [json.loads(line) for line in (WORK / 'vm-surface-translations-frozen.jsonl').read_text('utf8').splitlines()]
    result = []
    unresolved = []
    op_counts = Counter()
    by_pc = {pc: (op, arg, size) for pc, op, arg, size in P.instructions(parsed['vm_code'])}
    for row in candidates:
        offset = row['offset']
        source_refs = set(full_refs[offset]['pcs'])
        role = row['role']
        visible_refs = set(display.get(offset, set()))
        if role == 'unclassified_visible_vm_literal':
            visible_refs = source_refs
        missing = sorted(visible_refs - source_refs)
        if missing or not visible_refs:
            unresolved.append({'offset': offset, 'role': role, 'missing_pcs': missing, 'display_pcs': sorted(visible_refs), 'all_string_pcs': sorted(source_refs)})
        refs = []
        for pc in sorted(visible_refs):
            if pc not in by_pc:
                unresolved.append({'offset': offset, 'role': role, 'invalid_pc': pc})
                continue
            op, arg, size = by_pc[pc]
            assert op in (9, 10, 12) and arg == offset, (offset, pc, op, arg)
            op_counts[op] += 1
            refs.append({'pc': pc, 'opcode': op, 'original_offset': arg, 'size': size})
        result.append({'offset': offset, 'role': role, 'visible_pushes': refs, 'all_string_push_pcs': sorted(source_refs), 'non_display_references': sorted(source_refs - visible_refs)})
    save(report / 'vm-visible-string-push-trace.json', {'records': len(result), 'role_counts': dict(Counter((row['role'] for row in result))), 'visible_pushes_by_opcode': dict(op_counts), 'unresolved_count': len(unresolved), 'unresolved': unresolved, 'patch_built': False})
    (WORK / 'vm-visible-string-push-trace.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps({'records': len(result), 'visible_pushes_by_opcode': dict(op_counts), 'unresolved': len(unresolved), 'non_display_total': sum((len(row['non_display_references']) for row in result))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
