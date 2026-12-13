raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
sys.path[:0] = [str(EXTRACTION), str(EXTRACTION / '_lib')]
import vinculum_unpack as V
import bktr_romfs as B
from hoshioji_romfs import Romfs, Patch
from nsp_plainromfs import parse_romfs
import struct
base, = [p for p in SOURCE.glob('*.nsp') if '[v0]' in p.name]
update, = [p for p in SOURCE.glob('*.nsp') if '[v262144]' in p.name]
keys = B.load_keys(str(ROOT / _ptp_config.value('credentials_34319d1341')))
bn, _, _ = V.open_program(base, keys, WORK / 'unpacked', 'base')
un, _, _ = V.open_program(update, keys, WORK / 'unpacked', 'update')
try:
    bi, = [i for i, f in enumerate(bn.fsh) if f[8:12] == b'IVFC']
    ui, = [i for i, f in enumerate(un.fsh) if f[4] == 4]
    sec = B.pick_romfs_reader(bn, bi)
    patch = Patch(un, ui, sec)
    levels = [struct.unpack_from('<QQI', un.fsh[ui], 24 + i * 24) for i in range(6)]
    romfs = Romfs(patch.vread, levels, un.fsh[ui][200:232])
    files, _ = parse_romfs(romfs)
    records = []
    for name, offset, size in files:
        if not (name.startswith('Data/StreamingAssets/prefab/') and (name.endswith('.jp') or name.endswith('.manifest'))):
            continue
        path = WORK / 'unpacked/romfs' / name
        if path.exists():
            continue
        raw = romfs.read(offset, size)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        records.append(dict(path=name, bytes=size, sha256=sha(path)))
    save(DURABLE / '补充界面解包.json', records)
    log(f'技能入口已核验本体/更新CNMT和有效资源；补充解出其余界面及manifest {len(records)}项，用于全界面文字与字体引用审计。')
finally:
    bn.f.close()
    un.f.close()
