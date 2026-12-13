"""Authenticate and read the separate retail System BEA, without re-intake."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_55908fe685 as _ptp_config
import json
from pathlib import Path
import intake_resources as I
from _lib.bezel_voltage import members, unpack
from _lib.lua52 import parse, walk, dis
WORK = Path(__file__).resolve().parents[1]

def main():
    records = json.loads((WORK / 'analysis/package_identity.json').read_text(encoding='utf-8'))
    keys = I.B.load_keys(_ptp_config.value('input_57b7b7d389'))
    opened, programs = ([], {})
    try:
        for meta in records:
            if meta['cnmt_kind'] not in (128, 129):
                continue
            package = Path(meta['nsp'])
            entries = I.B.pfs0_list(str(package))
            program, = [r for r in meta['contents'] if r['kind'] == 1]
            entry, = [r for r in entries if r[0] == program['id'] + '.nca']
            ticket, = [r for r in entries if r[0].endswith('.tik')]
            assert entry[2] == program['bytes']
            nca = I.quiet(I.B.Nca, str(package), keys, str(WORK / 'packages/tickets' / ticket[0]), off=entry[1], size=entry[2])
            opened.append(nca)
            programs[meta['cnmt_kind']] = nca
        section, _, _ = I.view_for(programs[128])
        _, view, files = I.view_for(programs[129], section)
        wanted = {'System.nxonnx32.bea', 'DevSystem.nxonnx32.bea'}
        source_manifest, logical_manifest, units = ([], [], [])
        for name, off, size in files:
            if name not in wanted:
                continue
            raw = view.read(off, size)
            I.save(WORK / 'original/effective/romfs' / name, raw)
            source_manifest.append({'name': name, 'sha256': I.sha(raw), 'bytes': len(raw), 'ivfc_verified': True})
            for m in members(raw):
                logical, = [m[0]]
                blob = unpack(raw, m)
                target = WORK / 'analysis/system_members' / name / (logical + '.blob')
                assert not Path(logical).is_absolute() and '..' not in Path(logical).parts
                I.save(target, blob)
                logical_manifest.append({'archive': name, 'member': logical, 'signature': blob[:8].hex(), 'bytes': len(blob)})
                if blob[:4] == b'BZLA':
                    p = parse(blob[20:])
                    units.append({'archive': name, 'member': logical, 'protos': [{'path': path, 'consts': q['consts'], 'dis': list(dis(q))} for path, q in walk(p)]})
        assert len(source_manifest) == len(wanted)
        I.json_save('engine_system_inventory.json', {'sources': source_manifest, 'members': logical_manifest})
        I.json_save('engine_system_lua.json', units)
        print(json.dumps({'sources': source_manifest, 'members': logical_manifest, 'lua_units': len(units)}, ensure_ascii=False, indent=2))
    finally:
        for nca in opened:
            nca.f.close()
if __name__ == '__main__':
    main()
