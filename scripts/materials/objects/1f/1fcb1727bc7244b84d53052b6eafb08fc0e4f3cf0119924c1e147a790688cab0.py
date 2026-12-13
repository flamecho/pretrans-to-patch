"""Resolve this binary Addressables catalog's key-to-bundle references."""
import collections
import hashlib
import json
import re
import struct
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def u32(data, off):
    return struct.unpack_from('<I', data, off)[0] if 0 <= off <= len(data) - 4 else None

def scan():
    path = ROOT / 'romfs_v102/Data/StreamingAssets/aa/catalog.bin'
    data = path.read_bytes()
    physical = {Path(p).name: p for p, _, _ in json.loads((ROOT / 'effective_files.json').read_text('utf8')) if p.endswith('.bundle')}
    output = collections.defaultdict(set)
    strings = []
    for m in re.finditer(b'[\\x20-\\x7e]{3,}', data):
        a = m.start()
        n = u32(data, a - 4)
        if n is None or not 1 <= n <= 2000 or a + n > len(data):
            continue
        try:
            key = data[a:a + n].decode('ascii')
        except UnicodeDecodeError:
            continue
        strings.append(dict(offset=a, string=key))
        if u32(data, a - 16) != 8:
            continue
        ref = u32(data, a - 12)
        b = u32(data, ref) if ref is not None else None
        blen = u32(data, b - 4) if b is not None else None
        if b is None or blen != 39:
            continue
        name = data[b:b + blen].decode('ascii')
        if re.fullmatch('[0-9a-f]{32}\\.bundle', name):
            assert name in physical, (key, name)
            output[key].add(name)
    bybundle = collections.defaultdict(list)
    for key, bundles in output.items():
        assert len(bundles) == 1, (key, bundles)
        bybundle[next(iter(bundles))].append(key)
    suffixes = collections.Counter((Path(x).suffix.lower() for x in output))
    result = dict(catalog_sha256=hashlib.sha256(data).hexdigest(), physical_bundles=len(physical), referenced_bundles=len(bybundle), key_count=len(output), key_extensions=dict(suffixes), unmapped_bundles=sorted(set(physical) - set(bybundle)), bundles={b: dict(path=physical[b], keys=sorted(bybundle[b])) for b in sorted(bybundle)}, strings=strings)
    (ROOT / 'catalog_inventory.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print({k: v for k, v in result.items() if k not in ('bundles', 'strings', 'unmapped_bundles')})
    print('Unmapped', len(result['unmapped_bundles']))
    print('Non-media keys')
    media = ('.png', '.jpg', '.jpeg', '.tga', '.psd', '.wav', '.ogg', '.mp3', '.mp4', '.aif', '.aiff', '.m4v', '.asset', '.mat', '.ttf', '.otf')
    for key in output:
        if not key.lower().endswith(media):
            print(key, output[key])
    print('Assets/Fonts/Prefabs', [(k, list(v)) for k, v in output.items() if k.lower().endswith(('.asset', '.mat', '.ttf', '.otf', '.prefab'))])
if __name__ == '__main__':
    scan()
