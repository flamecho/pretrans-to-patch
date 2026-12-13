"""Export verified effective metadata and native main for offline layout analysis."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
from prepare_volonte import B, Patch, Romfs, cnmt, parse_romfs, parse_xci
from prepare_shini import main_nso

def main():
    work = Path(__file__).resolve().parents[1] / _ptp_config.value('input_68d17bcef5')
    output = work / 'native_effective'
    output.mkdir(exist_ok=True)
    source = Path(json.loads((work / 'source_manifest.json').read_text('utf-8'))['source'])
    keys = B.load_keys(_ptp_config.value('input_ae0f80c33a'))
    entries = {n: (o, s) for n, o, s in parse_xci(str(source))}
    metas = [cnmt(source, offset, keys) for n, (offset, size) in entries.items() if '.cnmt.' in n]
    base_info, = [m for m in metas if m['kind'] == 128]
    update_info, = [m for m in metas if m['kind'] == 129]
    assert base_info['title_id'] == 72253032733720576
    assert update_info['version'] == 196608
    opened = []
    try:
        for info in (base_info, update_info):
            program, = [r for r in info['contents'] if r['kind'] == 1]
            offset, size = entries[program['id'] + '.nca']
            ticket = next(work.glob('*.tik')) if info is update_info else None
            opened.append(B.Nca(str(source), keys, str(ticket) if ticket else None, off=offset, size=size))
        base, update = opened
        bidx, = [i for i in range(4) if base.fsh[i][8:12] == b'IVFC']
        uidx, = [i for i in range(4) if update.fsh[i][8:12] == b'IVFC']
        patch = Patch(update, uidx, B.pick_romfs_reader(base, bidx))
        levels = [struct.unpack_from('<QQI', update.fsh[uidx], 24 + 24 * i) for i in range(6)]
        romfs = Romfs(patch.vread, levels, update.fsh[uidx][200:232])
        files, _ = parse_romfs(romfs)
        name, off, size = next((f for f in files if f[0] == 'Data/Managed/Metadata/global-metadata.dat'))
        metadata = romfs.read(off, size)
        native = main_nso(update)
        for name, data in [('main', native), ('global-metadata.dat', metadata)]:
            target = output / name
            if target.exists():
                assert target.read_bytes() == data
            else:
                target.write_bytes(data)
            print(name, len(data), hashlib.sha256(data).hexdigest(), flush=True)
        print('IVFC', len(romfs.checked), 'blocks', flush=True)
    finally:
        for nca in opened:
            nca.f.close()
if __name__ == '__main__':
    main()
