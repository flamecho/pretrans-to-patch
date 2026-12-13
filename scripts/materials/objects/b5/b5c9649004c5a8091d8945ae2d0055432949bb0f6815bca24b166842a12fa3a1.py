"""Disassemble explicitly named ranges; print data pointer xrefs compactly."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import struct
import re
from capstone import Cs, CS_ARCH_ARM64, CS_ARCH_ARM, CS_MODE_ARM
p = argparse.ArgumentParser()
p.add_argument('name')
p.add_argument('ranges', nargs='*')
a = p.parse_args()
w = Path(__file__).resolve().parents[1] / (_ptp_config.value('input_512c0b0ae3') + a.name)
b = (w / 'main.flat').read_bytes()
c = Cs(CS_ARCH_ARM if a.name == 'shini' else CS_ARCH_ARM64, CS_MODE_ARM)
c.skipdata = True
if not a.ranges:
    for needle in (b'FONTDATA', b'SCRDATA', b'fontmaru', b'fontmin', b'ffu', b'UF', b'System', b'FONT'):
        for m in list(re.finditer(re.escape(needle), b))[:20]:
            addr = m.start()
            beg = b.rfind(b'\x00', max(0, addr - 60), addr) + 1
            end = b.find(b'\x00', addr)
            print('STR', hex(addr), b[beg:end][:160])
            refs = [m.start() for value in {addr, beg} for m in re.finditer(re.escape(struct.pack('<Q', value)), b)]
            if refs:
                print('POINTERS', [hex(x) for x in refs])
else:
    for arg in a.ranges:
        if ':' in arg:
            lo, hi = map(lambda v: int(v, 16), arg.split(':'))
        else:
            lo = int(arg, 16)
            hi = lo + 384
        print('RANGE', hex(lo), hex(hi))
        for i in c.disasm(b[lo:hi], lo):
            print(hex(i.address), i.mnemonic, i.op_str)
