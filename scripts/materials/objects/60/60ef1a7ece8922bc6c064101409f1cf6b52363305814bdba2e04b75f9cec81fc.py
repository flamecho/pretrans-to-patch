raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sqlite3, re, struct, json, importlib.util, sys
w = Path(_ptp_config.value('input_a5f3763a75'))
p = w / 'db/translation.sqlite'
c = sqlite3.connect(p.as_uri() + '?mode=ro', uri=True)
print('DATABASE')
for row in c.execute("select name,sql from sqlite_master where type='table'"):
    print(row)
    name = row[0].replace('"', '""')
    print('count', c.execute(f'select count(*) from "{name}"').fetchone())
    print('samples', c.execute(f'select * from "{name}" limit 4').fetchall())
d = (w / 'EBOOT.elf').read_bytes()
print('ELF header', d[:52].hex())
print('ASCII relevant')
strings = [(m.start(), m.group().decode('ascii')) for m in re.finditer(b'[\\x20-\\x7e]{4,}', d)]
for o, s in strings:
    if re.search('(font|fnt|pgf|jpn|ltn|\\.cpk|\\.dns|sceLib|sceFont|flash[0-9]|ms0|disc0)', s, re.I):
        print(hex(o), s[:250])
print('TAIL strings', strings[-100:])
for sig in [b'PGF0', b'UF', b'FNT', b'FONT', b'ART2', b'GIM', b'\x00\x01\x00\x00']:
    hits = [m.start() for m in re.finditer(re.escape(sig), d)]
    print('signature', sig, 'count', len(hits), 'first', list(map(hex, hits[:15])))
print('ELF sections')
shoff = struct.unpack_from('<I', d, 32)[0]
size, num, shstr = struct.unpack_from('<HHH', d, 46)
sects = [struct.unpack_from('<10I', d, shoff + i * size) for i in range(num)]
strs = sects[shstr]
b = d[strs[4]:strs[4] + strs[5]]
for i, x in enumerate(sects):
    name = b[x[0]:].split(b'\x00')[0].decode('ascii', 'replace')
    print(i, name, 'addr', hex(x[3]), 'off', hex(x[4]), 'size', hex(x[5]))
print('DEPENDENCIES')
deps = Path(_ptp_config.value('input_fed519feb6'))
sys.path.insert(0, str(deps))
for name in ['PIL', 'capstone', 'unicorn', 'fontTools', 'elftools']:
    print(name, importlib.util.find_spec(name))
