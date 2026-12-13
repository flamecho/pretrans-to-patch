"""Disassemble target-native window and typography calls, using this build's map."""
from pathlib import Path
import json, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'native_ui'))
sys.path.insert(0, str(ROOT / 'native_ui/vendor'))
from source_inventory import ROOT
import capstone

def main():
    methods = json.loads((ROOT / 'native_ui/native_method_map.json').read_text('utf8'))
    mem = (ROOT / 'native_ui/main.mem').read_bytes()
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    byaddr = {}
    for m in methods:
        if m.get('address'):
            byaddr.setdefault(m['address'], []).append(m)
    ordered = sorted(byaddr)
    selected = []
    for m in methods:
        if not m.get('address'):
            continue
        if m['type'] in ('MyUguiMessageWindow', 'TextMeshProNovelText', 'AdvCommandMessageWindowInit', 'AdvCommandMessageWindowChangeCurrent', 'AdvCommandText', 'AdvCommandTextMultiVoice', 'AdvMessageWindowManager', 'AdvUguiMessageWindowManager', 'UtageForTextMeshPro', 'FontFallbackSettingsRuntime') or ('MessageWindow' in m['type'] and m['name'] in ('DoCommand', 'Init', 'Change', 'GetWindowName')) or (m['type'] == 'TMP_Text' and m['name'] in ('get_margin', 'get_characterSpacing', 'get_textWrappingMode', 'CalculatePreferredValues')) or (m['type'] == 'TextMeshProUGUI' and m['name'] == 'GenerateTextMesh'):
            selected.append(m)
    out = []
    for m in selected:
        start = m['address']
        pos = ordered.index(start)
        end = ordered[pos + 1] if pos + 1 < len(ordered) else start + 3000
        lines = []
        for ins in md.disasm(mem[start:end], start):
            labels = ''
            if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
                target = int(ins.op_str[1:], 16)
                if target in byaddr:
                    labels = ' | '.join((x['type'] + '.' + x['name'] for x in byaddr[target]))
            lines.append(dict(address=ins.address, op=ins.mnemonic, args=ins.op_str, labels=labels))
        out.append(dict(**m, instructions=lines))
    (ROOT / 'font_layout/native_layout_calls.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
    for m in out:
        print(m['type'], m['name'], hex(m['address']), len(m['instructions']))
        if m['type'] in ('AdvCommandMessageWindowInit', 'AdvCommandMessageWindowChangeCurrent', 'MyUguiMessageWindow', 'FontFallbackSettingsRuntime') and m['name'] in ('DoCommand', 'OnAwake', 'Awake', 'Load', 'LoadFont'):
            for i in m['instructions']:
                print(hex(i['address']), i['op'], i['args'], i['labels'])
if __name__ == '__main__':
    main()
