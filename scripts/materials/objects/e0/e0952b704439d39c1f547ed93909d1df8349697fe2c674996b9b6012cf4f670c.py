"""Static CLI IL and string-use inventory; never loads game code for execution."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
import re
import dnfile
from dncil.cil.body.reader import read_method_body_from_bytes

def inspect(path):
    pe = dnfile.dnPE(str(path))
    owners = {}
    for typ in pe.net.mdtables.TypeDef:
        name = '.'.join((x for x in (str(typ.TypeNamespace), str(typ.TypeName)) if x))
        for item in typ.MethodList:
            owners[item.row_index] = name
    tables = {6: pe.net.mdtables.MethodDef, 10: pe.net.mdtables.MemberRef, 4: pe.net.mdtables.Field, 1: pe.net.mdtables.TypeRef, 2: pe.net.mdtables.TypeDef}

    def resolve(operand):
        if hasattr(operand, 'value'):
            token = operand.value
            table, rid = (token >> 24, token & 16777215)
            if table == 112:
                return {'token': token, 'string': str(pe.net.user_strings.get(rid))}
            if table in tables and rid:
                row = tables[table][rid - 1]
                return {'token': token, 'member': str(getattr(row, 'Name', getattr(row, 'TypeName', ''))), 'owner': owners.get(rid) if table == 6 else None}
            return {'token': token}
        return str(operand) if operand is not None else None
    methods = []
    for index, method in enumerate(pe.net.mdtables.MethodDef, 1):
        if not method.Rva:
            continue
        try:
            body = read_method_body_from_bytes(pe.get_data(method.Rva, 1048576))
        except Exception as error:
            raise RuntimeError((path.name, index, owners.get(index), str(method.Name))) from error
        il = [{'offset': ins.offset, 'opcode': ins.opcode.name, 'operand': resolve(ins.operand)} for ins in body.instructions]
        strings = [i['operand']['string'] for i in il if isinstance(i['operand'], dict) and 'string' in i['operand']]
        methods.append({'rid': index, 'owner': owners.get(index), 'name': str(method.Name), 'rva': method.Rva, 'strings': strings, 'il': il})
    write(ANALYSIS / 'managed' / (path.name + '.il.json'), methods)
    japanese = [{'rid': m['rid'], 'owner': m['owner'], 'method': m['name'], 'strings': m['strings']} for m in methods if any((re.search('[\u3040-ヿ㐀-鿿]', s) for s in m['strings']))]
    write(ANALYSIS / 'managed' / (path.name + '.visible-candidates.json'), japanese)
    print(path.name, 'methods', len(methods), 'methods with Japanese', len(japanese))
if __name__ == '__main__':
    for filename in ('Assembly-CSharp.dll', 'Utage.dll', 'Utage.Core.Runtime.dll', 'Unity.TextMeshPro.dll'):
        path = DATA / 'Managed' / filename
        if path.exists():
            inspect(path)
