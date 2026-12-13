raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json
work = Path(_ptp_config.value('input_753b6ee96b'))
sys.path.insert(0, str(work / 'pythonpkgs'))
import dnfile
from dncil.cil.body import CilMethodBody
from dncil.cil.body.reader import CilMethodBodyReaderBytes
p = dnfile.dnPE(str(work / 'windows_core' / 'Assembly-CSharp.dll'))
owner = {}
fieldowner = {}
for t in p.net.mdtables.TypeDef:
    n = (str(t.TypeNamespace) + '.' if str(t.TypeNamespace) else '') + str(t.TypeName)
    for m in t.MethodList:
        owner[id(m.row)] = n
    for f in t.FieldList:
        fieldowner[id(f.row)] = n
mapping = {1: 'TypeRef', 2: 'TypeDef', 4: 'Field', 6: 'MethodDef', 10: 'MemberRef', 27: 'TypeSpec', 43: 'MethodSpec'}

def desc(row):
    if hasattr(row, 'Method'):
        return desc(row.Method.row) + ' <' + row.Instantiation.value.hex() + '>'
    if hasattr(row, 'TypeName'):
        return (str(row.TypeNamespace) + '.' if str(row.TypeNamespace) else '') + str(row.TypeName)
    if hasattr(row, 'Name'):
        n = str(row.Name)
        if hasattr(row, 'Class'):
            try:
                n = desc(row.Class.row) + '::' + n
            except:
                pass
        return (owner.get(id(row), fieldowner.get(id(row), '')) + '::' + n).lstrip(':')
    return str(row)

def opstr(op):
    if hasattr(op, 'value'):
        tok = op.value
        typ = tok >> 24
        rid = tok & 16777215
        try:
            if typ == 112:
                return repr(p.net.user_strings.get(rid).value)
            if typ in mapping:
                return desc(getattr(p.net.mdtables, mapping[typ]).rows[rid - 1]) + ' [' + hex(tok) + ']'
        except Exception as e:
            return str(op) + ' err=' + str(e)
    return str(op)
selected = {'GameScript', 'TitleScript', 'AfterStoryScript', 'WAS.ScenarioController', 'WAS.WASmessage', 'WAS.WASselect', 'WAS.WASselectlabel', 'WAS.WASendselect', 'WAS.WAScall', 'WAS.ScriptLauncherController', 'WAS.WASutil', 'WAS.TextController', 'WAS.TextLayerDat', 'WAS.LabelDat', 'WAS.SelectDat', 'WAS.ResourceUtil', '<TextUpdate>c__Iterator0', '<selectComplete>c__Iterator3', 'SelectLabelController', 'GlobalConfig', 'WAS.WASif', 'WAS.WASparams', '<loadSystemDat>c__Iterator0', 'CGMemoryScript', 'MemoScript', 'TelopScript', 'LuckyPointScript', 'AlbumScript'}
with (work / 'managed_il_v3.txt').open('w', encoding='utf-8') as out:
    for t in p.net.mdtables.TypeDef:
        n = (str(t.TypeNamespace) + '.' if str(t.TypeNamespace) else '') + str(t.TypeName)
        if n not in selected:
            continue
        print('\nTYPE', n, file=out)
        for f in t.FieldList:
            print('FIELD', str(f.row.Name), f.row.Signature.value.hex(), file=out)
        for mr in t.MethodList:
            m = mr.row
            print('\nMETHOD', n + '::' + str(m.Name), 'RVA', hex(m.Rva), 'SIG', m.Signature.value.hex(), file=out)
            if not m.Rva:
                continue
            try:
                body = CilMethodBody(CilMethodBodyReaderBytes(p.get_data(m.Rva)))
                for i in body.instructions:
                    print(f"{i.offset:04x} {i.opcode.name:15s} {(opstr(i.operand) if i.operand is not None else '')}", file=out)
            except Exception as e:
                print('ERROR', repr(e), file=out)
print('wrote managed_il.txt')
