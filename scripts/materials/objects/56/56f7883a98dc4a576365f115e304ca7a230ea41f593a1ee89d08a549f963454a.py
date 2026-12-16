"""Interpret actual saved IL fragments in Python; never execute target CLR code.

Only the default-target and selected-assignment fragments plus new pure helpers
are interpreted. Engine/table reads and expression construction are explicit
stubs. This proves their arguments, not Unity scheduling or runtime rendering.
"""
from project_common import *
from collections import Counter
import re
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from build_choice_flow_fix import BASE, STAGE, REGRESSION


class Ref:
    def __init__(self, owner, key):
        self.owner, self.key = owner, key

    def get(self):
        return self.owner[self.key]

    def set(self, value):
        self.owner[self.key] = value


class Cpu:
    def __init__(self, evidence):
        self.helpers = {method['name']: method for method in evidence['helpers']}
        self.static = {}
        self.context = None
        self.steps = 0

    @staticmethod
    def field(name):
        return name.split('::')[-1]

    def call(self, method, args, new=False):
        name, owner = method['name'], method['owner']
        if method['method'] in self.helpers:
            return self.run(self.helpers[method['method']], args)
        if new:
            if owner.startswith('System.Collections.Generic.Dictionary'):
                return {}
            if owner.startswith('System.Nullable'):
                return args[0]
        if owner.startswith('System.Collections.Generic.Dictionary'):
            obj = args[0]
            if name == 'Add':
                assert args[1] not in obj
                obj[args[1]] = args[2]
                return None
            if name == 'TryGetValue':
                args[2].set(obj.get(args[1]))
                return args[1] in obj
        if owner.startswith('System.Collections.Generic.List'):
            if name == 'Add':
                args[0].append(args[1])
                return None
            if name == 'get_Item':
                return args[0][args[1]]
        if owner == 'System.String':
            if name == 'Concat':
                values = args[0] if len(args) == 1 else args
                return ''.join('' if x is None else str(x) for x in values)
            if name in ('Equals', 'op_Equality'):
                return args[0] == args[1]
            if name == 'IsNullOrEmpty':
                return args[0] is None or args[0] == ''
            if name == 'StartsWith':
                return args[0].startswith(args[1])
            if name == 'Substring':
                return args[0][args[1]:args[1] + args[2]] if len(args) == 3 else args[0][args[1]:]
            if name == 'get_Length':
                return len(args[0])
        if owner == 'Utage.TextGet' and name == 'tbl':
            _, table, key, column, _mask = args
            assert table == 'SelectTbl' and key == self.context['key']
            return self.context['row'].get(column, '')
        if name == 'get_Param' or name == 'get_DefaultParam':
            return 'parameter-stub'
        if name == 'GetParameter':
            # Only explicit av pointers are read by this fragment. Their raw
            # stored value is unchanged by v7 and v8; use a deterministic token.
            return 'RAW_PARAMETER:' + args[1]
        if name in ('CreateExpression', 'CreateExpressionBoolean'):
            return {'expression': args[1]}
        if name == 'get_ErrorMsg':
            return None
        raise AssertionError(('Unmodelled call', method, args))

    def run(self, method, args, start=0, stop=None, local_values=None):
        code = method['instructions']
        loc = [None] * len(method['locals'])
        if local_values:
            for key, value in local_values.items():
                loc[key] = value
        stack = []
        pc = start
        while pc < len(code) and pc != stop:
            self.steps += 1
            if self.steps > 15_000_000:
                raise AssertionError('CPU model exceeded instruction budget')
            ins = code[pc]
            op, value = ins['op'], ins.get('value')
            pc += 1
            if op.startswith('ldarg.'):
                stack.append(args[int(op.split('.')[-1])])
            elif op in ('ldarg', 'ldarg.s'):
                stack.append(args[value])
            elif op in ('ldstr',):
                stack.append(value)
            elif op == 'ldnull':
                stack.append(None)
            elif op.startswith('ldc.i4.'):
                tail = op.split('.')[-1]
                stack.append(value if tail == 's' else (-1 if tail == 'm1' else int(tail)))
            elif op == 'ldc.i4':
                stack.append(value)
            elif op in ('ldloc', 'ldloc.s'):
                stack.append(loc[value])
            elif op.startswith('ldloc.'):
                stack.append(loc[int(op.split('.')[-1])])
            elif op in ('stloc', 'stloc.s'):
                loc[value] = stack.pop()
            elif op.startswith('stloc.'):
                loc[int(op.split('.')[-1])] = stack.pop()
            elif op in ('ldloca', 'ldloca.s'):
                stack.append(Ref(loc, value))
            elif op == 'ldfld':
                stack.append(stack.pop()[self.field(value)])
            elif op == 'stfld':
                data, obj = stack.pop(), stack.pop()
                obj[self.field(value)] = data
            elif op == 'ldsfld':
                stack.append(self.static.get(value))
            elif op == 'stsfld':
                self.static[value] = stack.pop()
            elif op == 'dup':
                stack.append(stack[-1])
            elif op == 'pop':
                stack.pop()
            elif op == 'newarr':
                stack.append([None] * stack.pop())
            elif op == 'stelem.ref':
                item, index, array = stack.pop(), stack.pop(), stack.pop()
                array[index] = item
            elif op in ('call', 'callvirt', 'newobj'):
                count = value['args'] + int(value['has_this'] and op != 'newobj')
                values = stack[-count:] if count else []
                if count:
                    del stack[-count:]
                result = self.call(value, values, new=op == 'newobj')
                if value['returns'] != 'System.Void' or op == 'newobj':
                    stack.append(result)
            elif op.startswith('brtrue') or op.startswith('brfalse'):
                item = stack.pop()
                # An allocated empty Dictionary/List is a non-null CLR object.
                truth = item is not None and item is not False and item != 0
                if truth == op.startswith('brtrue'):
                    pc = value
            elif op in ('br', 'br.s'):
                pc = value
            elif op in ('castclass', 'unbox.any', 'nop'):
                pass
            elif op in ('sub', 'add'):
                right, left = stack.pop(), stack.pop()
                stack.append(left - right if op == 'sub' else left + right)
            elif op == 'ret':
                return stack.pop() if stack else None
            else:
                raise AssertionError(('Unmodelled opcode', op))
        assert not stack, ('nonempty fragment stack', stack)
        return loc


def grids(tree):
    return {g['name'].split(':')[-1]: g for g in tree['settingList']}


def choice_rows(tree):
    grid = grids(tree)['SelectTbl{}']
    header = grid['rows'][0]['strings']
    return {row['strings'][0]: dict(zip(header, row['strings']))
            for row in grid['rows'][3:] if not row['isEmpty'] and not row['isCommentOut']}


def fragment(method, column):
    code = method['instructions']
    points = [index for index, ins in enumerate(code)
              if ins['op'] == 'ldstr' and ins['value'] == column]
    assert len(points) == 1
    start = points[0] - 4
    assert code[start]['op'] == 'ldarg.1'
    target_field = 'event_jumpLabel' if column == 'target' else 'event_selectedExp'
    end_field = next(index for index in range(points[0], len(code))
                     if code[index]['op'] == 'ldfld' and code[index]['value'].endswith('::' + target_field))
    end = next(index for index in range(end_field, len(code))
               if code[index]['op'] == 'callvirt' and code[index]['value']['name'] == 'Add') + 1
    return start, end


def main(stage=STAGE, evidence_path=None, output_path=None):
    evidence = load(evidence_path or REGRESSION / 'actual-choice-il.v8.json')
    original = load(ANALYSIS / 'utage/object_795.json')
    source_rows = choice_rows(original)
    env = UnityPy.load(str(stage / 'sharedassets0.assets'))
    obj = next(o for o in env.objects if o.path_id == 795)
    nodes = load(EXTRACTION / 'scripts/_lib/utage_crown_nodes.json')
    actual = obj.read_typetree(nodes=TypeTreeNode.from_list(nodes['795']), check_read=True)
    patch_rows = choice_rows(actual)
    assert set(source_rows) == set(patch_rows)
    cfg = load(ANALYSIS / 'managed-transform-config.v7.json')

    def display(value):
        value = cfg['aliases'].get(value, value)
        for old, new in sorted(cfg['names'].items(), key=lambda p: -len(p[0])):
            if old != '声':
                value = value.replace(old, new)
        return value

    # Label identity/order is read from the source book and is byte-identical in
    # all candidate resource files. Preserve original missing/disabled targets.
    book = load(ANALYSIS / 'utage/object_796.json')
    labels = []
    for grid in book['importGridList']:
        for row in grid['rows']:
            if not row['isEmpty'] and not row['isCommentOut'] and row['strings'] and row['strings'][0].startswith('*'):
                labels.append(row['strings'][0][1:])
    first = {}
    for ordinal, label in enumerate(labels):
        first.setdefault(label, ordinal)
    name_grid = grids(original)['NameTbl{}']
    name_header = name_grid['rows'][0]['strings']
    names = [dict(zip(name_header, r['strings'])).get('chara') for r in name_grid['rows'][3:]]
    names = [name for name in names if name]
    cpu = Cpu(evidence)
    fragments = {(mode, column): fragment(evidence[mode], column)
                 for mode in ('source', 'broken', 'repaired') for column in ('target', 'fname')}
    results = []
    counts = Counter()
    for key, source in source_rows.items():
        candidate = patch_rows[key]
        cname, en, _sn, _item = key.rsplit('_', 3)
        contexts = names if source['text'].startswith('●') else [None]
        for name in contexts:
            source_text = name if name is not None else source['text']
            actual_text = display(name if name is not None else candidate['text'])
            records = {}
            for mode in ('source', 'broken', 'repaired'):
                row = source if mode == 'source' else candidate
                visible = source_text if mode == 'source' else actual_text
                records[mode] = {}
                for column in ('target', 'fname'):
                    command = {'cname': cname, 'en': en, 'fn': key,
                               'event_jumpLabel': [], 'event_selectedExp': [], 'selectedExp': None}
                    cpu.context = {'key': key, 'row': row}
                    start, stop = fragments[mode, column]
                    cpu.run(evidence[mode], [command, 'engine-stub'], start, stop,
                            {0: 'setting-data-stub', 2: visible})
                    records[mode][column] = command['event_jumpLabel' if column == 'target' else 'event_selectedExp'][0]
            expected = records['source']['target']
            repaired = records['repaired']['target']
            assert repaired == expected, (key, name, records)
            counts['target_contexts_checked'] += 1
            counts['broken_targets_differ_from_original'] += records['broken']['target'] != expected
            if expected not in first:
                counts['original_missing_target_contexts_preserved'] += 1
            if source.get('target'):
                assert records['broken']['target'] == repaired
                counts['explicit_targets_preserved'] += 1
            original_assignment = records['source']['fname']
            if source.get('fname') == 'ME' and not source.get('av'):
                assert records['repaired']['fname'] == records['broken']['fname']
                counts['chinese_first_person_assignments_preserved'] += 1
            else:
                assert records['repaired']['fname'] == original_assignment, (key, records)
            # Everything outside the two fallback consumers stays frozen.
            assert all(source.get(c, '') == candidate.get(c, '') for c in ('target', 'flag', 'fname', 'av', 'type', 'x', 'y'))
            results.append({'key': key, 'dynamic_character': name,
                            'source_target': expected, 'broken_target': records['broken']['target'],
                            'repaired_target': repaired, 'visible_text_frozen_v7': actual_text,
                            'original_first_label_ordinal': first.get(expected),
                            'source_assignment': original_assignment,
                            'broken_assignment': records['broken']['fname'],
                            'repaired_assignment': records['repaired']['fname']})
    identity = next(m for m in evidence['helpers'] if '::CrownChineseChoiceIdentity(' in m['name'])
    for key, value in [(None, None), (None, '自定义名'), ('unknown_row', '自定义名'), ('unknown_row', '瓦伊尔')]:
        assert cpu.run(identity, [key, value]) == value
    actual_map = next(iter(cpu.static.values()))
    assert all(actual_map[key] == row['text'] for key, row in source_rows.items())
    reported = next(r for r in results if r['key'] == 'op_1_1_1')
    assert reported['source_target'] == reported['repaired_target'] == 'op_1_はい'
    assert reported['broken_target'] == 'op_1_是'
    assert reported['original_first_label_ordinal'] is not None
    assert counts['broken_targets_differ_from_original'] > 1000
    report = {'all_checks_passed': True, 'runtime_tested': False, 'target_code_executed': False,
              'source_rows': len(source_rows), 'counts': dict(counts), 'actual_il_instructions_interpreted': cpu.steps,
              'reported_failure_reproduced': reported, 'unknown_and_null_passthrough_checks': 4,
              'only_changed_existing_method': evidence['changed_existing_method'],
              'assembly_sha256': sha(stage / 'Managed/Assembly-CSharp.dll'),
              'resource_sha256': sha(stage / 'sharedassets0.assets'),
              'model_scope': 'Actual saved IL target/assignment fragments and new helpers; table/parameter reads and expression objects stubbed; no Unity scheduler, input, GPU, or target CLR execution',
              'original_missing_targets': 'Recorded unchanged, not invented or enabled',
              'results': results}
    write(output_path or REGRESSION / 'choice-cpu-verification.v8.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'results'}, ensure_ascii=False, indent=2), flush=True)
    return report


if __name__ == '__main__':
    main()
