#!/bin/bash
set -e
cd "${PTP_INPUT_03830429D0}"
HACTOOL="${PTP_INPUT_1A6F389F80}"
XCI="${PTP_INPUT_38E610F1C3}"
NSP="${PTP_INPUT_8BB46FB159}"

echo "== 1) XCI -> xci_out"
"$HACTOOL" -k prod.keys -x -t xci --outdir=xci_out "$XCI" 2>&1 | grep -v "Failed to match" | tail -2

echo "== 2) Program NCA -> romfs"
"$HACTOOL" -k prod.keys -x -t nca --romfsdir=romfs "xci_out/secure/4a29fd2357303b2f74d15a38b61fa73b.nca" 2>&1 | grep -v "Failed to match" | tail -2

echo "== 3) NSP files extract"
python - << 'PYEOF'
import struct, os
p = r"${PTP_INPUT_8BB46FB159}"
f = open(p,'rb'); d = f.read(0x4000)
count, strsize, res = struct.unpack('<III', d[4:16])
off = 0x10; ents=[]
for i in range(count):
    o,s,so,r2 = struct.unpack('<QQII', d[off:off+0x18]); off+=0x18
    ents.append((o,s,so))
strtab = d[off:off+strsize]; base = off+strsize
os.makedirs('nsp_raw', exist_ok=True)
for o,s,so in ents:
    j = strtab.find(b'\0',so); nm = strtab[so:j].decode()
    f.seek(base+o); open('nsp_raw/'+nm,'wb').write(f.read(s))
    print(' ext', nm, s)
PYEOF

echo "== 4) apply BKTR patch -> upd_romfs"
"$HACTOOL" -k prod.keys -x -t nca --titlekey=USER_SUPPLIED_TITLE_KEY \
  --basenca=xci_out/secure/4a29fd2357303b2f74d15a38b61fa73b.nca \
  --romfsdir=upd_romfs "nsp_raw/634d9c702e8749a2a1761b97c6e22293.nca" 2>&1 | grep -v "Failed to match" | tail -2

echo "== DONE =="
ls -la romfs/DATA_ORG.BIN upd_romfs/DATA_PK.BIN
