raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, hashlib, json
sys.path.insert(0, _ptp_config.value('input_e9754cc4e4'))
from cpk import CPK
w = Path(sys.argv[1])
pairs = [('base_story', w / 'source_romfs' / 'Sullyland Nursery Rhyme [01005E5023A0A000][v0][Base]' / 'CONTENTS' / 'STORY.cpk'), ('base_system', w / 'source_romfs' / 'Sullyland Nursery Rhyme [01005E5023A0A000][v0][Base]' / 'CONTENTS' / 'SYSTEM.cpk'), ('patched_story', w / 'current_payload' / 'STORY.cpk'), ('patched_system', w / 'current_payload' / 'SYSTEM.cpk')]
out = w / 'unpacked'
report = {}
for key, path in pairs:
    c = CPK(str(path))
    dest = out / key
    if not any(dest.rglob('*')):
        n = c.extract_all(str(dest))
    else:
        n = sum((1 for f in dest.rglob('*') if f.is_file()))
    members = []
    for e in c.entries:
        if not e.get('name'):
            continue
        f = dest.joinpath(*e['name'].replace('\\', '/').split('/'))
        h = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None
        members.append({'name': e['name'], 'size': f.stat().st_size if f.exists() else None, 'sha256': h})
    report[key] = {'container': str(path), 'container_bytes': path.stat().st_size, 'cpk_members': len(c.entries), 'extracted': n, 'members': members}
    print(key, 'members', len(c.entries), 'extracted', n, 'dir', dest)
(w / 'cpk_members.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
