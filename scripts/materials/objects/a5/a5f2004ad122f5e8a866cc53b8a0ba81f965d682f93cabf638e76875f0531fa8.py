"""Print selected native ranges for the current GHP rendering review."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
ROOT = Path(__file__).resolve().parents[1]
image = (ROOT / _ptp_config.value('input_f1256d7000')).read_bytes()
c = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
ranges = [(int(a, 16), int(z, 16)) for a, z in zip(sys.argv[1::2], sys.argv[2::2])]
for a, z in ranges:
    for i in c.disasm(image[a:z], a):
        print(hex(i.address), i.mnemonic, i.op_str)
