from __future__ import annotations
import collections
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '_pydeps'))
import UnityPy
TAG_RE = re.compile('</?[A-Za-z_][A-Za-z0-9_]*(?:"[^"]*"|[^>"])*?/?>')
ATTR_RE = re.compile('([A-Za-z_][A-Za-z0-9_]*)\\s*=\\s*"([^"]*)"')

def unpack_table(method):
    stack, fields = ([], {})
    for ins in method['il']:
        op, arg = (ins['op'], ins['arg'])
        if op.startswith('ldc.i4.'):
            value = arg if op in {'ldc.i4.s'} else -1 if op.endswith('m1') else int(op.rsplit('.', 1)[-1])
            stack.append((value, None))
        elif op in {'ldc.i4', 'ldc.r4', 'ldc.r8', 'ldc.i8'}:
            stack.append((arg, None))
        elif op == 'ldstr':
            stack.append((arg['str'], {'method_token': method['token'], 'il_offset': ins['offset'], 'owner': method['owner']}))
        elif op == 'newarr':
            count = stack.pop()[0]
            stack.append(([None] * count, None))
        elif op == 'dup':
            stack.append(stack[-1])
        elif op in {'box', 'nop'}:
            pass
        elif op == 'stelem.ref':
            value = stack.pop()
            index = stack.pop()[0]
            array = stack.pop()[0]
            assert array[index] is None
            array[index] = value
        elif op == 'stsfld':
            fields[arg.rsplit('::', 1)[-1]] = stack.pop()[0]
        elif op == 'ldsfld' and arg == 'String::Empty':
            stack.append(('', None))
        elif op == 'ret':
            assert not stack
        else:
            raise RuntimeError((op, arg))
    columns = [v[0] for v in fields['table']]
    data_key = next((k for k in fields if k != 'table'))
    data = fields[data_key]
    if not columns:
        assert not data
        return {'owner': method['owner'], 'columns': [], 'rows': []}
    assert len(data) % len(columns) == 0
    rows = []
    for start in range(0, len(data), len(columns)):
        rows.append({column: {'value': data[start + n][0], 'site': data[start + n][1]} for n, column in enumerate(columns)})
    return {'owner': method['owner'], 'columns': columns, 'rows': rows}

def main():
    ms = json.loads((ROOT / 'extract/managed_methods.json').read_text(encoding='utf-8'))
    tables, errors = ([], [])
    for m in ms:
        if m['owner'].startswith('Sqt.') and m['name'] == '.cctor':
            try:
                tables.append(unpack_table(m))
            except Exception as exc:
                errors.append({'owner': m['owner'], 'error': str(exc)})
    (ROOT / 'extract/managed_tables.json').write_text(json.dumps(tables, ensure_ascii=False, indent=2), encoding='utf-8')
    callers = []
    for m in ms:
        if m['owner'].startswith('Sqt.'):
            continue
        hits = [i for i in m['il'] if 'Sqt.' in str(i['arg'])]
        if hits:
            callers.append({'owner': m['owner'], 'name': m['name'], 'hits': hits})
    (ROOT / 'extract/table_references.json').write_text(json.dumps(callers, ensure_ascii=False, indent=2), encoding='utf-8')
    asset = ROOT / 'extract/cache/psarc/Media/resources.assets'
    env = UnityPy.load(str(asset))
    scripts, binary = ([], [])
    tags, attributes = (collections.Counter(), collections.defaultdict(collections.Counter))
    nameplates = collections.Counter()
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        ta = obj.read()
        b = ta.m_Script if isinstance(ta.m_Script, bytes) else ta.m_Script.encode('utf-8', 'surrogateescape')
        if not b.startswith(b'\xff\xfe'):
            binary.append({'id': obj.path_id, 'name': ta.m_Name, 'size': len(b), 'prefix': b[:24].hex()})
            continue
        text = b[2:].decode('utf-16-le')
        scripts.append({'id': obj.path_id, 'name': ta.m_Name, 'characters': len(text)})
        for line in text.splitlines():
            if line.lstrip().startswith(('＠', '@')):
                nameplates[line.strip()] += 1
            if line.lstrip().startswith('//'):
                continue
            for match in TAG_RE.finditer(line):
                token = match.group()
                tag = re.match('</?([\\w]+)', token).group(1)
                tags[tag] += 1
                for key, value in ATTR_RE.findall(token):
                    attributes[f'{tag}.{key}'][value] += 1
    result = {'managed_tables': len(tables), 'table_errors': errors, 'table_callers': callers, 'scripts': scripts, 'binary_assets': binary, 'tags': dict(tags), 'attributes': {k: dict(v) for k, v in attributes.items()}, 'nameplates': dict(nameplates)}
    (ROOT / 'extract/patch_surface_inventory.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Tables', len(tables), 'errors', errors)
    print('Text scripts', len(scripts), 'binary', len(binary), 'tags', dict(tags))
    print('Nameplates', dict(nameplates))
    for t in tables:
        if t['owner'].count('.') == 2 and t['owner'].split('.')[1] in {'ALL', 'BV', 'FG', 'PR'}:
            print('TABLE', t['owner'], len(t['rows']), t['columns'])
    for m in callers:
        print('CALLER', m['owner'], m['name'], len(m['hits']))
if __name__ == '__main__':
    main()
