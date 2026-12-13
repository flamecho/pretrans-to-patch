raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_4fe007b1e7'))
from revision_common import *
from digit_scd import decompress_lzs
import struct
for path in [WORK / 'original_CORE.dec'] + list((WORK / 'romfs/Data/UI').glob('*.lzs')):
    if path.name.endswith('.lzs'):
        if not any((c in path.name.upper() for c in ('SYSTEM', 'MESSAGE', 'WINDOW', 'LOG', 'COMMON', 'CONFIG', 'MAIN', 'NAME'))):
            continue
        data = decompress_lzs(path.read_bytes())
    else:
        data = path.read_bytes()
    print('ASSET', path.name, 'SIZE', len(data))
    for i in range(min(64, len(data) // 64)):
        row = data[i * 64:(i + 1) * 64]
        raw = row[16:64].split(b'\x00', 1)[0]
        try:
            name = raw.decode('ascii')
        except UnicodeDecodeError:
            continue
        if not name:
            continue
        off, size = struct.unpack_from('<II', row, 4)
        if not 4096 <= off <= len(data) - size:
            continue
        print(i, name, hex(off), size, data[off:off + 24].hex())
