"""Title-local read-only extraction from supplied XCI with section validation."""
import _ptp_source_config_2d6f900037 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path[:0] = [str(W / 'pydeps'), _ptp_config.value('input_58fe3730bf'), _ptp_config.value('input_d82ba7d444')]
from night_ns_resources import ResourceReader
from prepare_shini import main_nso
from audit_shini_translation import flat_nso

def main():
    source, = list(W.glob('*.xci'))
    reader = ResourceReader(source, W / 'source_identity')
    rows = []
    try:
        (W / 'romfs_files.json').write_text(json.dumps({n: s for n, (_, s) in reader.entries.items()}, ensure_ascii=False, indent=2), 'utf-8')
        for name in reader.entries:
            if name in ['SCRIPT.PAK', 'PARAM.PAK'] or name.startswith('font_switch_1920/'):
                dest = W / 'resources' / name
                assert not dest.exists(), dest
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(reader.read(name))
                rows.append({'path': name, 'bytes': dest.stat().st_size, 'sha256': hashlib.sha256(dest.read_bytes()).hexdigest()})
                print('EXTRACTED', name, dest.stat().st_size, flush=True)
        nso = main_nso(reader.nca)
        flat = flat_nso(nso)
        (W / 'main').write_bytes(nso)
        (W / 'main.flat').write_bytes(flat)
        identity = {'title_id': f'{reader.nca.title_id:016X}', 'main_sha256': hashlib.sha256(nso).hexdigest(), 'build_id': nso[64:96].hex().upper(), 'resources': rows, 'runtime_tested': False, 'font_preview_pending': True}
        (W / 'source_identity.json').write_text(json.dumps(identity, ensure_ascii=False, indent=2), 'utf-8')
        print(json.dumps(identity, ensure_ascii=False), flush=True)
    finally:
        reader.close()
if __name__ == '__main__':
    main()
