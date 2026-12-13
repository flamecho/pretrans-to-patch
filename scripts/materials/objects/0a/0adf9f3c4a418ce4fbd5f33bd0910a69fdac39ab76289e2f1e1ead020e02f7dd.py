"""Record actual base/update differences in the extracted non-media resources."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, open_effective, parse_romfs, sha

def main():
    inventory = json.loads((ROOT / 'source_inventory.json').read_text('utf8'))
    original, effective, base, update, *_ = open_effective()
    old = {name: (offset, size) for name, offset, size in parse_romfs(original)[0]}
    new = {name: (offset, size) for name, offset, size in parse_romfs(effective)[0]}
    rows = []
    for name, entry in inventory['exported'].items():
        if not name.startswith('Data/'):
            continue
        offset, size = new[name]
        raw = effective.read(offset, size)
        assert sha(raw) == entry['sha256']
        before = original.read(*old[name]) if name in old else None
        rows.append(dict(path=name, base_bytes=len(before) if before is not None else None, update_bytes=len(raw), base_sha256=sha(before) if before is not None else None, update_sha256=sha(raw), changed=before != raw))
        print('changed' if before != raw else 'equal', name, flush=True)
    report = dict(status='PASS_effective_resource_comparison', source_inventory_sha256=sha((ROOT / 'source_inventory.json').read_bytes()), scope='All 25 exported original Data dependencies; source media content is not inspected.', files=rows, changed=sum((x['changed'] for x in rows)), runtime_tested=False)
    (ROOT / 'source_revision_comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    base.f.close()
    update.f.close()
if __name__ == '__main__':
    main()
