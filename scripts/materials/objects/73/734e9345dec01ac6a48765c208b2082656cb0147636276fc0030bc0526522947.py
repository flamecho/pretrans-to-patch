"""Interpret constant array initializers without executing any game code."""
from collections import Counter
import json
from project import *

def value(item):
    return item.get('value') if isinstance(item, dict) else item

def main():
    types = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    tables = []
    errors = []
    for typ in types:
        if not typ['type'].startswith('Sqt.'):
            continue
        method = next((m for m in typ['methods'] if m['name'] == '.cctor'), None)
        if not method:
            continue
        stack = []
        fields = {}
        instructions = method['instructions'] or []
        if isinstance(instructions, dict):
            instructions = [instructions]
        try:
            for instruction in instructions:
                op, operand = (instruction['op'], instruction['operand'])
                if op == 'ldstr':
                    stack.append({'value': operand, 'method_token': method['token'], 'il_offset': instruction['offset']})
                elif op.startswith('ldc.i4.') and op not in {'ldc.i4.s'}:
                    stack.append(-1 if op == 'ldc.i4.m1' else int(op.rsplit('.', 1)[1]))
                elif op in {'ldc.i4', 'ldc.i4.s'}:
                    stack.append(int(operand))
                elif op in {'ldc.r4', 'ldc.r8'}:
                    stack.append(float(operand))
                elif op == 'ldnull':
                    stack.append(None)
                elif op == 'ldsfld' and operand == 'System.String System.String::Empty':
                    stack.append({'value': '', 'empty_field': True})
                elif op == 'newarr':
                    stack.append([None] * value(stack.pop()))
                elif op == 'dup':
                    stack.append(stack[-1])
                elif op == 'box':
                    pass
                elif op == 'stelem.ref':
                    item = stack.pop()
                    index = value(stack.pop())
                    array = stack.pop()
                    array[index] = item
                elif op == 'stsfld':
                    fields[operand.rsplit('::', 1)[1]] = stack.pop()
                elif op in {'nop', 'ret'}:
                    pass
                else:
                    raise ValueError(op + ' ' + str(operand))
            assert not stack
            if {'table', 'data'} <= set(fields):
                columns = [value(x) for x in fields['table']]
                if not columns:
                    assert not fields['data']
                    tables.append({'type': typ['type'], 'columns': [], 'rows': []})
                    continue
                assert len(fields['data']) % len(columns) == 0
                rows = []
                for index in range(0, len(fields['data']), len(columns)):
                    rows.append(dict(zip(columns, fields['data'][index:index + len(columns)])))
                tables.append({'type': typ['type'], 'columns': columns, 'rows': rows})
        except Exception as error:
            errors.append({'type': typ['type'], 'error': str(error)})
    save(WORK / 'sqt_tables.json', tables)
    save(WORK / 'sqt_parse_errors.json', errors)
    print('tables', len(tables), 'errors', errors, flush=True)
    for table in tables:
        print(table['type'], len(table['rows']), table['columns'], flush=True)
    save(DURABLE / '内嵌表结构清单.json', [{'type': t['type'], 'rows': len(t['rows']), 'columns': t['columns']} for t in tables])
    log(f'静态解释托管常量数组：还原{len(tables)}个Sqt表及列关系，{len(errors)}个初始化器需单独核对。辞典按实际ID/标题/解释字段定位，避免字符串堆去重造成漏项；没有运行游戏代码。')
if __name__ == '__main__':
    main()
