raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_b8a76f7bb3'))
spec = importlib.util.spec_from_file_location('solomon_extract', _ptp_config.value('input_b4711e239f'))
extractor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extractor)

def main():
    data = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    entries = extractor.read_entries(data)
    directory = data[entries[1][0]:sum(entries[1])]
    count, pad = struct.unpack_from('<II', directory)
    offsets = struct.unpack_from(f'<{count}I', directory, 8)
    print('directory', len(entries), count, pad, offsets[:10], directory[:96].hex())
    strings = [(m.start(), m.group().decode('ascii')) for m in re.finditer(b'data/[^\\x00\\r\\n]{2,180}', directory)]
    print('name examples', strings[:12], 'count', len(strings))
    names = [text for off, text in strings]
    scores = []
    for delta in range(-32, 33):
        matching = total = 0
        for i, name in enumerate(names):
            if not name.endswith('.at3') or not 0 <= i + delta < len(entries):
                continue
            total += 1
            off, size = entries[i + delta]
            matching += data[off:off + 4] == b'RIFF'
        scores.append((matching, total, delta))
    best = max(scores)
    assert best[0] == best[1] and best[1] > 100
    delta = best[2]
    output = WORK / 'members'
    output.mkdir(exist_ok=True)
    inventory = []
    for i, (off, size) in enumerate(entries):
        name = names[i - delta] if 0 <= i - delta < len(names) else ''
        blob = data[off:off + size]
        row = {'index': i, 'offset': off, 'size': size, 'name': name, 'magic': blob[:16].hex(), 'sha256': hashlib.sha256(blob).hexdigest()}
        inventory.append(row)
        if i < 12 or any((key in name.lower() for key in ('font', 'pct_mess', 'script_', 'sysscn', 'name'))) or (size > 100 and (not name.endswith('.at3')) and (not name.endswith('dummy.dat')) and ('font' in name.lower())):
            destination = output / f"{i:05d}_{Path(name).name or 'unnamed.bin'}"
            if not destination.exists():
                destination.write_bytes(blob)
    (REPORT / 'resource-inventory.json').write_text(json.dumps({'delta': delta, 'riff_score': best, 'data_sha256': hashlib.sha256(data).hexdigest(), 'entries': inventory}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('delta', best)
    for row in inventory:
        if row['index'] < 15 or any((s in row['name'].lower() for s in ('font', 'mess', 'sys', 'name'))):
            print(row)
    print('extensions', Counter((Path(x).suffix for x in names)))
if __name__ == '__main__':
    main()
