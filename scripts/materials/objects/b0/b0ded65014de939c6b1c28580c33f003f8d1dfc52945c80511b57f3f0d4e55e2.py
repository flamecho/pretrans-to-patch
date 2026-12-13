"""Decode only this build's native typography readers and runtime overrides."""
from pathlib import Path
import bisect, collections, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
import lz4.block
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
OUT = ROOT / 'font_layout'

def native():
    nso = (ROOT / 'source_cache/main_v101').read_bytes()
    assert nso[:4] == b'NSO0'
    flags, = struct.unpack_from('<I', nso, 12)
    memory = bytearray()
    for i, p in enumerate((16, 32, 48)):
        offset, address, size = struct.unpack_from('<III', nso, p)
        compressed, = struct.unpack_from('<I', nso, 96 + i * 4)
        raw = nso[offset:offset + (compressed if flags & 1 << i else size)]
        if flags & 1 << i:
            raw = lz4.block.decompress(raw, uncompressed_size=size)
        assert len(raw) == size
        if len(memory) < address:
            memory.extend(bytes(address - len(memory)))
        memory[address:address + size] = raw
    records = json.loads((ROOT / 'native_ui/native_modules.json').read_text('utf8'))
    bytype = {ti: im['name'] for im in records['images'] for ti in range(im['type_start'], im['type_start'] + im['type_count'])}
    methods = json.loads((ROOT / 'native_ui/metadata_methods.json').read_text('utf8'))
    address_map = collections.defaultdict(list)
    for m in methods:
        m['module'] = bytype.get(m['declaring_type'])
        module = records['modules'].get(m['module'])
        if not module:
            continue
        index = (m['token'] & 16777215) - 1
        assert 0 <= index < module['count']
        m['address'] = struct.unpack_from('<Q', memory, module['pointers'] + index * 8)[0]
        if m['address']:
            address_map[m['address']].append(m)
    return (memory, methods, address_map)

def main():
    memory, methods, address_map = native()
    addresses = sorted(address_map)
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    selected = []
    whole = {'MyUguiMessageWindow', 'TextMeshProNovelText', 'AdvCommandMessageWindowInit', 'AdvCommandMessageWindowChangeCurrent', 'AdvCommandText', 'AdvCommandTextMultiVoice', 'AdvMessageWindowManager', 'AdvUguiMessageWindowManager', 'UtageForTextMeshPro', 'FontFallbackSettingsRuntime', 'FontSettings', 'TextMeshProRuby', 'CharData', 'AdvUguiMessageWindowTMP'}
    getters = {'get_margin', 'get_characterSpacing', 'set_characterSpacing', 'get_wordSpacing', 'set_wordSpacing', 'get_lineSpacing', 'get_enableWordWrapping', 'get_overflowMode', 'get_fontSize', 'set_fontSize', 'get_enableAutoSizing', 'get_fontScale', 'get_fontAsset', 'get_fontSharedMaterial', 'GenerateTextMesh', 'CalculatePreferredValues'}
    for m in methods:
        if not m.get('address'):
            continue
        if not (m['type'] in whole or (m['type'] in ('TMP_Text', 'TextMeshProUGUI') and m['name'] in getters) or (m['type'] == 'TMP_FontAsset' and m['name'] in ('get_atlasPopulationMode', 'get_sourceFontFile', 'get_faceInfo')) or (m['type'] == 'TMP_Settings' and m['name'] == 'get_defaultFontAsset')):
            continue
        start = m['address']
        i = bisect.bisect_right(addresses, start)
        end = addresses[i] if i < len(addresses) else start + 2048
        lines = []
        for ins in dis.disasm(memory[start:end], start):
            labels = ''
            if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
                target = int(ins.op_str[1:], 16)
                labels = ' | '.join((x['type'] + '.' + x['name'] for x in address_map.get(target, [])))
            lines.append(dict(address=ins.address, op=ins.mnemonic, args=ins.op_str, labels=labels))
        selected.append(dict(**m, instructions=lines))
    (OUT / 'native_layout_calls.json').write_text(json.dumps(selected, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (OUT / 'native_method_map.json').write_text(json.dumps(methods, ensure_ascii=False) + '\n', encoding='utf8')
    (OUT / 'main.mem').write_bytes(memory)
    for m in selected:
        print(m['type'], m['name'], hex(m['address']), len(m['instructions']))
        if m['type'] in ('MyUguiMessageWindow', 'UtageForTextMeshPro', 'TMP_Text', 'TMP_FontAsset') and len(m['instructions']) < 120:
            for i in m['instructions']:
                print(hex(i['address']), i['op'], i['args'], i['labels'])
if __name__ == '__main__':
    main()
