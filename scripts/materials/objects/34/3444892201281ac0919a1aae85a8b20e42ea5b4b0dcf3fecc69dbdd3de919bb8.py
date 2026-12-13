raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import sys, json, hashlib, struct
from pathlib import Path
from collections import Counter
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, _ptp_config.value('input_0439a5cdb3'))
from cpk import CPK

def main():
    p = W / 'dec/data.cpk'
    assert p.read_bytes()[:4] == b'CPK '
    a = CPK(str(p))
    try:
        records = [{k: v for k, v in e.items() if isinstance(v, (str, int, float, bool))} for e in a.entries]
        (W / 'cpk_inventory.json').write_text(json.dumps(dict(header=a.hdr, entries=records), ensure_ascii=False, indent=2, default=str), encoding='utf-8')
        print('CPK', len(a.entries), dict(Counter((e['name'].split('/')[0] for e in a.entries))))
        root = W / 'source'
        selected = []
        for e in a.entries:
            n = e['name']
            if n.startswith('script/') or any((s in n.lower() for s in ('font', '.ttf', '.otf', '.fnt', '.pgf'))):
                dst = root / n
                dst.parent.mkdir(exist_ok=True, parents=True)
                dst.write_bytes(a.raw(e))
                selected.append(n)
        print('FONTS', [e['name'] for e in a.entries if any((s in e['name'].lower() for s in ('font', '.ttf', '.otf', '.fnt', '.pgf')))])
        print('SELECTED', len(selected))
    finally:
        a.f.close()
    print('DEC_FILES', [(p.relative_to(W / 'dec').as_posix(), p.stat().st_size) for p in (W / 'dec').glob('*') if p.is_file()])
if __name__ == '__main__':
    main()
