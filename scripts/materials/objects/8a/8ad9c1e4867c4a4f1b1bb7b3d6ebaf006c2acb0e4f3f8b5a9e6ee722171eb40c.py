"""Resolve local reference NID-name cases without executing the application."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, struct, sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from query_reference_binary import B, at, addr
md = Cs(CS_ARCH_X86, CS_MODE_64)
pvf = (W / 'research/libpvf.elf').read_bytes()
for ordinal in range(43):
    nid = struct.unpack_from('<I', pvf, 58580 + ordinal * 4)[0]
    candidates = []
    for m in re.finditer(re.escape(struct.pack('<I', nid)), B[:23744000]):
        for lo in range(max(0, m.start() - 4), m.start()):
            ins = list(md.disasm(B[lo:lo + 8], addr(lo), count=1))
            if not ins or ins[0].mnemonic != 'cmp':
                continue
            try:
                if int(ins[0].op_str.rsplit(', ', 1)[1], 0) & 4294967295 != nid:
                    continue
            except ValueError:
                continue
            ins = list(md.disasm(B[lo:lo + 40], addr(lo), count=6))
            for j in ins:
                if j.mnemonic == 'ret':
                    break
                if j.mnemonic == 'lea' and '[rip +' in j.op_str:
                    rel = int(j.op_str.split('[rip + ')[1].split(']')[0], 16)
                    try:
                        dest_at = at(j.address + j.size + rel)
                        s = B[dest_at:dest_at + 90].split(b'\x00', 1)[0]
                    except StopIteration:
                        continue
                    if s.startswith(b'scePvf'):
                        candidates.append(s.decode())
            for i in ins:
                if i.mnemonic == 'je':
                    dest = int(i.op_str, 16)
                    scan = list(md.disasm(B[at(dest):at(dest) + 70], dest, count=12))
                    for j in scan:
                        if j.mnemonic == 'lea' and '[rip +' in j.op_str:
                            rel = int(j.op_str.split('[rip + ')[1].split(']')[0], 16)
                            try:
                                dest_at = at(j.address + j.size + rel)
                                s = B[dest_at:dest_at + 90].split(b'\x00', 1)[0]
                            except StopIteration:
                                continue
                            if s.startswith(b'scePvf') and len(s) < 90:
                                candidates.append(s.decode())
                    break
    print(f'{nid:08X}', ' '.join(sorted(set(candidates))))
