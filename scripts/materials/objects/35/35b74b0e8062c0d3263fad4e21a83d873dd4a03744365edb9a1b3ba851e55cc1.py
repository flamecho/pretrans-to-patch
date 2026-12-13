"""Lead-generating whole-game-module literal references and focused consumer evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict, Counter
import json
import re
import struct
from native_probe import Probe, u64
from continue_intake import W, save, progress

def main():
    p = Probe()
    litoff, litsize = p.pairs[0]
    pool, ps = p.pairs[1]
    literals = []
    for i in range(litsize // 8):
        length, pos = struct.unpack_from('<II', p.md, litoff + i * 8)
        literals.append(p.md[pool + pos:pool + pos + length].decode('utf8'))
    refs = defaultdict(list)
    game = [m for m in p.methods if m['image'] == 'Assembly-CSharp.dll' and m['rva']]
    for m in game:
        regs = {}
        for x in p.dis.disasm(p.body(m), m['rva']):
            op = x.op_str
            if x.mnemonic in {'adrp', 'adr'}:
                match = re.fullmatch('(x\\d+), #(0x[0-9a-f]+)', op)
                if match:
                    regs[match[1]] = int(match[2], 16)
            elif x.mnemonic == 'add':
                match = re.fullmatch('(x\\d+), (x\\d+), #(0x[0-9a-f]+|\\d+)', op)
                if match and match[2] in regs:
                    regs[match[1]] = regs[match[2]] + int(match[3], 0)
                else:
                    regs.pop(op.split(',')[0], None)
            elif x.mnemonic == 'mov':
                pair = op.split(', ')
                if len(pair) == 2 and pair[1] in regs:
                    regs[pair[0]] = regs[pair[1]]
                else:
                    regs.pop(pair[0], None)
            elif x.mnemonic == 'ldr':
                match = re.fullmatch('(x\\d+), \\[(x\\d+)(?:, #(0x[0-9a-f]+|\\d+))?\\]', op)
                if match and match[2] in regs:
                    addr = regs[match[2]] + int(match[3] or '0', 0)
                    if 0 <= addr <= len(p.mem) - 8:
                        v = u64(p.mem, addr)
                        regs[match[1]] = v
                        if v <= len(p.mem) - 8 and v >= 0:
                            token = u64(p.mem, v)
                            if token >> 29 == 5 and token & 1:
                                index = (token & 536870911) >> 1
                                if index < len(literals):
                                    refs[index].append(dict(method=m['type'] + '.' + m['name'], rva=m['rva'], instruction=x.address, slot=v))
                    else:
                        regs.pop(match[1], None)
                else:
                    regs.pop(op.split(',')[0], None)
            elif x.mnemonic in {'bl', 'blr'}:
                for i in range(19):
                    regs.pop('x' + str(i), None)
    candidates = json.loads((W / 'metadata_japanese_candidates.json').read_text('utf8'))
    for row in candidates:
        row['references'] = refs.get(row['index'], [])
    save(W / 'metadata_japanese_xrefs.json', candidates)
    save(W / 'all_game_literal_xrefs.json', dict(refs))
    print('Japanese reference owners', Counter((ref['method'] for row in candidates for ref in row['references'])))
    print('Non-filter candidates:')
    for row in candidates:
        owners = sorted({r['method'] for r in row['references']})
        if not any(('NgWord' in s or 'NGWord' in s or 'NGWords' in s or ('Filter' in s) for s in owners)):
            print(row['index'], repr(row['source'][:200]), owners)
    focus = [m for m in p.methods if m['type'] in {'GameManager', 'OHLib', 'LogScrollCtrl'} and m['name'] in {'LoadLocTextCSV', 'LocName', 'LocText', 'makeItemTable', 'makeListTable', 'getItemText', 'OnUpdateItem', 'OnPostSetupItems'}]
    (W / 'native_ui_and_log_trace.txt').write_text(p.dump(focus), 'utf8')
    save(W / 'module_literal_scan_scope.json', dict(methods=len(game), module='Assembly-CSharp.dll', regions=[[m['rva'], len(p.body(m))] for m in game], linear_symbolic_leads_only=True, warning='Unreported literal does not prove unused; candidates reconciled against separate consumers and source assets.'))
    progress('已扫描本作2436个游戏模块方法中的字面量引用，区分姓名输入禁用词/调试日志与可见文字；继续逐项补译界面遗漏，姓名宏修复另列台账，不混入软换行差分。')
if __name__ == '__main__':
    main()
