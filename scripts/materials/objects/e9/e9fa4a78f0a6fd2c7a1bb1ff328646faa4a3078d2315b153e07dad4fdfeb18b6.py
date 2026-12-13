"""Version-bound read-only native text, xrefs, VM binding and font leads."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
import a64_refs
FLAT = (WORK / 'main.flat').read_bytes()
NSO = (WORK / 'exefs/main').read_bytes()
TEXT_SIZE = struct.unpack_from('<I', NSO, 24)[0]
XREFS = a64_refs.refs(FLAT, TEXT_SIZE)
DIS = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
DIS.skipdata = True

def assembly(start, size):
    assert start % 4 == 0 and start + size <= len(FLAT)
    return [f'{address:08x}: {mnemonic} {operands}' for address, length, mnemonic, operands in DIS.disasm_lite(FLAT[start:start + size], start)]

def main():
    if len(sys.argv) > 1:
        size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 384
        print('\n'.join(assembly(int(sys.argv[1], 0), size)))
        return
    strings = []
    ro_mem, ro_len = struct.unpack_from('<II', NSO, 36)
    for match in re.finditer(b'[^\\0]{2,400}\\0', FLAT[ro_mem:ro_mem + ro_len]):
        raw = match[0][:-1]
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError:
            continue
        target = ro_mem + match.start()
        if not (re.search('[ぁ-ヿ一-鿿]', text) or any((v in text for v in ('wndInst', 'wndFont', 'TalkText', 'FontSize', 'advfont', 'sysfont')))):
            continue
        refs = [pc for pc, address in XREFS.items() if address == target]
        packed = struct.pack('<Q', target)
        pointers = [m.start() for m in re.finditer(re.escape(packed), FLAT) if m.start() % 8 == 0]
        strings.append({'address': target, 'text': text, 'direct_code_xrefs': refs, 'u64_pointer_leads': pointers, 'contexts': [{'at': pc, 'assembly': assembly(max(0, pc - 32), 160)} for pc in refs]})
    dump('native_analysis/strings_and_xrefs.json', strings)
    print(json.dumps([{k: v for k, v in row.items() if k != 'contexts'} for row in strings], ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
