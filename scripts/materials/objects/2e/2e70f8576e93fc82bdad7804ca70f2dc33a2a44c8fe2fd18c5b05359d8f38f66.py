raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from native_choices import *
from kaleido_native_tables import literals

def main():
    _, orig, mod = load_native()
    original_lits = literals((WORK / 'original/global-metadata.dat').read_bytes())
    with zipfile.ZipFile(BASE) as archive:
        localized_lits = literals(archive.read(image_tools.METADATA_MEMBER))
    methods = dump_methods()
    by_addr = defaultdict(list)
    for m in methods:
        if m['address']:
            by_addr[m['address']].append(m['class'] + '.' + m['name'])
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for span in sys.argv[1:]:
        pc, end = [int(at, 16) for at in span.split('-')]
        reg = {}
        for at, size, op, operands in dis.disasm_lite(mod[pc:end], pc):
            more = ''
            if at in by_addr:
                print('\n' + ', '.join(by_addr[at][:4]))
            if op in ('b', 'bl') and operands.startswith('#0x'):
                more = ','.join(by_addr[int(operands[1:], 16)][:4])
            if op == 'adrp':
                r, page = operands.split(', #')
                reg[r] = int(page, 16)
            elif op == 'ldr':
                m = re.fullmatch('(x\\d+), \\[(x\\d+)(?:, #(0x[0-9a-f]+|\\d+))?\\]', operands)
                if m:
                    dst, base, offset = m.groups()
                    addr = reg.get(base, -65536) + int(offset or '0', 0)
                    reg.pop(dst, None)
                    if 0 <= addr <= len(mod) - 8:
                        pointer, = struct.unpack_from('<Q', mod, addr)
                        if pointer >> 28 == 10 and pointer & 1:
                            lit = (pointer & 536870911) >> 1
                            if lit < len(localized_lits):
                                more = f'{lit}: {localized_lits[lit]!r}'
                                if lit < len(original_lits) and localized_lits[lit] != original_lits[lit]:
                                    more += ' (was ' + repr(original_lits[lit]) + ')'
                        elif 111149056 <= pointer < len(mod):
                            reg[dst] = pointer
            changed = '*' if mod[at:at + size] != orig[at:at + size] else ' '
            print(f'{at:08x}{changed} {op:9s} {operands:30s} {more}')
if __name__ == '__main__':
    main()
