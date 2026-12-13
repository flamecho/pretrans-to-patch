from __future__ import annotations
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '_pydeps'))
import dnfile
from dncil.cil.body.reader import read_method_body_from_bytes
from dncil.clr.token import StringToken, Token

def main():
    dll = ROOT / 'dec/Media/Managed/Assembly-CSharp.dll'
    pe = dnfile.dnPE(str(dll))
    owners, field_owners = ({}, {})
    for t in pe.net.mdtables.TypeDef:
        full = f'{t.TypeNamespace}.{t.TypeName}'.strip('.')
        owners.update({i.row_index: full for i in t.MethodList})
        field_owners.update({i.row_index: full for i in t.FieldList})

    def resolve(op):
        if isinstance(op, StringToken):
            return {'str': str(pe.net.user_strings.get(op.rid).value)}
        if isinstance(op, Token):
            table = pe.net.mdtables.tables.get(op.table)
            if table and 0 < op.rid <= len(table.rows):
                row = table.rows[op.rid - 1]
                if op.table == 6:
                    return f'{owners.get(op.rid)}::{row.Name}'
                if op.table == 4:
                    return f'{field_owners.get(op.rid)}::{row.Name}'
                if hasattr(row, 'Name'):
                    owner = ''
                    if hasattr(row, 'Class'):
                        cls = row.Class.row
                        owner = str(getattr(cls, 'TypeName', getattr(cls, 'Name', '')))
                    return f'{owner}::{row.Name}'
                if hasattr(row, 'TypeName'):
                    return f'{row.TypeNamespace}.{row.TypeName}'
            return hex(op.value)
        if isinstance(op, (list, str, int, float, type(None))):
            return op
        return str(op)
    methods = []
    for index, method in enumerate(pe.net.mdtables.MethodDef, 1):
        if not method.Rva:
            continue
        try:
            body = read_method_body_from_bytes(pe.get_data(method.Rva))
            ins = [{'offset': i.offset, 'op': i.opcode.name, 'arg': resolve(i.operand)} for i in body.instructions]
            methods.append({'token': hex(100663296 + index), 'rva': method.Rva, 'owner': owners.get(index), 'name': str(method.Name), 'il': ins})
        except Exception as exc:
            methods.append({'owner': owners.get(index), 'name': str(method.Name), 'error': str(exc)})
    out = ROOT / 'extract/managed_methods.json'
    out.write_text(json.dumps(methods, ensure_ascii=False, indent=2), encoding='utf-8')
    refs = []
    for m in methods:
        relevant = [n for n, ins in enumerate(m.get('il', [])) if re.search('font|characterinfo|humming|textmesh|guistyle|set_font', str(ins['arg']), re.I)]
        if relevant or re.search('font|textdraw', m['owner'] or '', re.I):
            refs.append(m)
    (ROOT / 'extract/font_managed_references.json').write_text(json.dumps(refs, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Parsed methods', len(methods), 'errors', sum(('error' in m for m in methods)), 'font refs', len(refs))
    for m in refs:
        print(m['owner'], m['name'], len(m.get('il', [])))
if __name__ == '__main__':
    main()
