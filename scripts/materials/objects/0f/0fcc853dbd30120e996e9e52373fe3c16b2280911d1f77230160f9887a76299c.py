"""Bounded AArch64 ADRP/ADD literal leads, not a control-flow proof."""
import json
import re
from pathlib import Path
import capstone
import numpy as np
WORK = Path(__file__).resolve().parents[1]
OUT = WORK / 'analysis/native'

def sx(value, bits):
    return value - (1 << bits) if value & 1 << bits - 1 else value

def main():
    b = (OUT / 'main.flat.bin').read_bytes()
    a = json.loads((OUT / 'analysis.json').read_text(encoding='utf-8'))
    strings = json.loads((OUT / 'rodata_strings.json').read_text(encoding='utf-8'))
    targets = {s['va']: s['text'] for s in strings if re.search('HUDT_MainText|HUDT_Backlog_|HUDT_.*Name|綺龍|千影|雪之丞|新羅|沙門|GetLocalize|SetFont|SetPaneText|GetCharaName', s['text']) and len(s['text']) < 100}
    pages = {va & ~4095 for va in targets}
    words = np.frombuffer(b[:a['segments'][0]['size']], dtype='<u4')
    hits = []
    for index in np.flatnonzero(words & 2667577344 == 2415919104):
        index = int(index)
        w = int(words[index])
        reg = w & 31
        imm = sx((w >> 5 & 524287) << 2 | w >> 29 & 3, 21)
        page = (index * 4 & ~4095) + (imm << 12)
        if page not in pages:
            continue
        for j in range(index + 1, min(index + 13, len(words))):
            op = int(words[j])
            if op & 4290772992 == 2432696320 and op >> 5 & 31 == reg:
                addr = page + (op >> 10 & 4095)
                if addr in targets:
                    hits.append({'adrp_pc': index * 4, 'add_pc': j * 4, 'va': addr, 'text': targets[addr]})
    (OUT / 'literal_xref_leads.json').write_text(json.dumps(hits, ensure_ascii=False, indent=2), encoding='utf-8')
    cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    lines = []
    for h in hits:
        lines.append(f'\n## {h}\n')
        start, end = (max(0, h['adrp_pc'] - 128), h['add_pc'] + 160)
        lines.extend((f'{i.address:08x}: {i.mnemonic:9} {i.op_str}' for i in cs.disasm(b[start:end], start)))
    (OUT / 'literal_xref_windows.txt').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps(hits, ensure_ascii=False, indent=2))
    print('RELATED', [s for s in strings if re.search('Scenario|AdvSystem|Message|Speaker|CharaName|Font|LineSpace', s['text']) and len(s['text']) < 80 and (not s['text'].startswith('_Z'))][:110])
if __name__ == '__main__':
    main()
