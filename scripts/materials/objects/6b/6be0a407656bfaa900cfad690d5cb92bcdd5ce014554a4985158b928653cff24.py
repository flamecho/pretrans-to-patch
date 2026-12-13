"""Record exact game-native consumers for the newly found visible literals."""
import bisect
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from native_text_xrefs import relocated_slots
from project import *

def main():
    script = load(WORK / 'native/script.json')
    names = {r['Address']: r['Name'] for r in script['ScriptMethod']}
    literals = {r['Address']: r['Value'] for r in script['ScriptString']}
    blob = (WORK / 'original/main.flat').read_bytes()
    slots = relocated_slots(blob)
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    cases = [('DialogGameQuit.Open', 33856416, 33856832), ('ItemSaveLoad.SetThumbnail', 33876432, 33877312), ('AdvTitleBack.ActiveDialog', 34152592, 34152720), ('ContentChapterScenario.ButtonDecide', 34187440, 34188080), ('AdvChoice.GetMessage', 34501680, 34501888)]
    for name, start, end in cases:
        output = []
        for i in md.disasm(blob[start:end], start):
            comment = ''
            if i.mnemonic in ('bl', 'b') and i.op_str.startswith('#0x'):
                comment = names.get(int(i.op_str[1:], 16), '')
            output.append(f'{i.address:x}: {i.mnemonic} {i.op_str}' + (f' ; {comment}' if comment else ''))
        text = '\n'.join(output)
        (WORK / f'{name}.asm').write_text(text, 'utf-8')
        print(name, text)
    print('READER NEWLINE', {hex(addr): repr(literals.get(slots.get(addr))) for addr in (50453856, 50450160)})
    progress('原生显示路径已核实：SetMessage将最多三条脚本文本用换行连接；发现此前遗漏的原生剧情梗概标题、前后选项提示等文字，正逐项补译。')
if __name__ == '__main__':
    main()
