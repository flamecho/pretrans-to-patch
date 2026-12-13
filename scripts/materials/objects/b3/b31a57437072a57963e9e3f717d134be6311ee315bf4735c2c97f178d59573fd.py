raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import subprocess
import json
SOURCE = Path(_ptp_config.value('input_98babf0f2b'))
STATE = Path(_ptp_config.value('input_a6f164a010'))
ZIP = _ptp_config.value('input_8c31742699')
STATE.mkdir(parents=True, exist_ok=True)
(STATE / 'archive_lists').mkdir(exist_ok=True)

def inspect(p):
    proc = subprocess.run([ZIP, 'l', '-slt', '-ba', '-sccUTF-8', str(p)], capture_output=True, encoding='utf-8', errors='strict', timeout=180)
    entries = []
    for block in proc.stdout.split('\n\n'):
        row = {}
        for line in block.splitlines():
            if ' = ' in line:
                k, v = line.split(' = ', 1)
                row[k] = v
        if 'Path' in row:
            entries.append(row)
    item = {'name': p.name, 'size': p.stat().st_size, 'returncode': proc.returncode, 'stderr': proc.stderr, 'entries': entries}
    (STATE / 'archive_lists' / (p.stem + '.json')).write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding='utf-8')
    files = [e for e in entries if e.get('Folder') != '+']
    counts = Counter((Path(e['Path']).suffix.lower() or '(none)' for e in files))
    candidates = [e for e in files if Path(e['Path']).suffix.lower() in {'.xp3', '.dat', '.pck', '.pak', '.arc', '.pac', '.mes', '.scn', '.scr', '.ks', '.tjs', '.txt', '.iso', '.bin', '.rgssad', '.rgss2a', '.rgss3a', '.rpgmvp', '.rvdata2', '.mfa', '.ext', '.noa', '.cmp', '.wsc', '.npa', '.npk', '.adb', '.db', '.spt', '.lsb', '.exe'}]
    interesting = sorted(candidates, key=lambda e: (-int(e.get('Size') or 0), e['Path']))[:10]
    return {'name': p.name, 'size': p.stat().st_size, 'file_count': len(files), 'unpacked_bytes': sum((int(e.get('Size') or 0) for e in files)), 'extensions': dict(counts.most_common(12)), 'interesting': [{'path': e['Path'], 'size': int(e.get('Size') or 0)} for e in interesting], 'returncode': proc.returncode}
if __name__ == '__main__':
    files = sorted((p for p in SOURCE.iterdir() if p.is_file()), key=lambda p: p.name)
    with ThreadPoolExecutor(max_workers=4) as pool:
        items = list(pool.map(inspect, files))
    (STATE / 'inventory.json').write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
    for i, item in enumerate(items, 1):
        print(f"{i:02d} {item['name']} | {item['file_count']} files | {item['unpacked_bytes'] / 1024 ** 3:.2f} GiB | {item['extensions']}")
        for row in item['interesting'][:6]:
            print(f"   {row['size']:>11} {row['path']}")
