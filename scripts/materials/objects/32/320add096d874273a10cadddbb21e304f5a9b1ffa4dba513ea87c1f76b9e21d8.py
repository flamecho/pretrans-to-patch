"""Read-only literal-pointer leads across this exact NSO's text section."""
import bisect
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from project import *

def relocated_slots(blob):
    mod = struct.unpack_from('<I', blob, 4)[0]
    dynamic = mod + struct.unpack_from('<i', blob, mod + 4)[0]
    tags = {}
    for pos in range(dynamic, dynamic + 4096, 16):
        tag, value = struct.unpack_from('<QQ', blob, pos)
        tags[tag] = value
        if not tag:
            break
    result = {}
    for pos in range(tags[7], tags[7] + tags[8], tags[9]):
        target, info, addend = struct.unpack_from('<QQq', blob, pos)
        if info & 4294967295 == 1027:
            result[target] = addend
    return result

def main():
    blob = (WORK / 'original/main.flat').read_bytes()
    slots = relocated_slots(blob)
    literals = {r['Address']: r['Value'] for r in load(WORK / 'native/script.json')['ScriptString']}
    wanted = {' -あらすじ-  \n', 'ゲームを終了しますか？', 'タイトルに戻りますか？', '前の選択肢', '次の選択肢', 'セーブ', '使用する', '主人公ON/OFF', 'スチルをすべて見た', 'フルコンプスチルを見た', '残メモリ: {0:D5}MB', '押されてます！'}
    target_slots = {addr: literals[pointer] for addr, pointer in slots.items() if literals.get(pointer) in wanted}
    script = load(WORK / 'native/script.json')
    methods = sorted(script['ScriptMethod'], key=lambda x: x['Address'])
    starts = [r['Address'] for r in methods]
    print('slots', {hex(k): v for k, v in target_slots.items()}, flush=True)
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    import re
    regs, leads = ({}, [])
    nso = (WORK / 'original/main').read_bytes()
    _, text_start, text_size = struct.unpack_from('<3I', nso, 16)
    for addr, size, mnemonic, operands in md.disasm_lite(blob[text_start:text_start + text_size], text_start):
        if mnemonic == 'adrp':
            m = re.fullmatch('(x\\d+), #0x([0-9a-f]+)', operands)
            if m:
                regs[m[1]] = (int(m[2], 16), addr)
        elif mnemonic == 'ldr':
            m = re.fullmatch('x\\d+, \\[(x\\d+)(?:, #0x([0-9a-f]+))?\\]', operands)
            if m and m[1] in regs:
                page, pc = regs[m[1]]
                address = page + int(m[2] or '0', 16)
                if addr - pc < 4096 and address in target_slots:
                    index = bisect.bisect_right(starts, addr) - 1
                    method = methods[index]
                    leads.append({'literal': target_slots[address], 'pointer_slot': hex(address), 'instruction': hex(addr), 'method': method['Name'], 'method_start': hex(method['Address'])})
        if mnemonic not in ('adrp', 'str', 'stp', 'cmp', 'tst', 'cbz', 'cbnz', 'tbz', 'tbnz'):
            dest = operands.split(',', 1)[0]
            if dest in regs:
                regs.pop(dest)
        if mnemonic in ('ret', 'b', 'br'):
            regs.clear()
    save(WORK / 'native_literal_xrefs.json', leads)
    save(REPORT / '原生显示文字引用核验.json', {'scan_start': hex(text_start), 'scan_size': text_size, 'source_sha256': file_sha(WORK / 'original/main'), 'xref_leads': leads, 'scope': 'Selected UI literals; debug/table keys remain unchanged'})
    for lead in leads:
        print(lead, flush=True)
if __name__ == '__main__':
    main()
