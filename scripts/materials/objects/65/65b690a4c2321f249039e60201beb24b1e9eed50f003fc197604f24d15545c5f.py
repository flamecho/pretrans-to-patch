raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import argparse, gzip, hashlib, json, os, stat, sys
ROOTS = [Path(_ptp_config.value('input_fdcaf90576')), Path(_ptp_config.value('input_aa2f794e11')), Path(_ptp_config.value('input_e35e332343'))]
CLOSEOUT = Path(_ptp_config.value('input_748ddff799'))
PLAN = CLOSEOUT / 'content_inventory.json'

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def inventory(root):
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise RuntimeError(f'not a directory: {root}')
    rows = []
    dirs = 0
    total = 0
    for current, dn, fn in os.walk(root, topdown=True, followlinks=False):
        cur = Path(current)
        dn.sort()
        fn.sort()
        for d in list(dn):
            p = cur / d
            s = p.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
                raise RuntimeError(f'reparse/link directory refused: {p}')
            dirs += 1
        for name in fn:
            p = cur / name
            s = p.lstat()
            if not stat.S_ISREG(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
                raise RuntimeError(f'non-regular/reparse file refused: {p}')
            if getattr(s, 'st_nlink', 1) != 1:
                raise RuntimeError(f'hardlinked file refused ({s.st_nlink}): {p}')
            row = {'path': p.relative_to(root).as_posix(), 'bytes': s.st_size, 'sha256': sha(p)}
            rows.append(row)
            total += s.st_size
    rows.sort(key=lambda x: x['path'])
    sig = hashlib.sha256()
    for r in rows:
        sig.update(f"{r['path']}\t{r['bytes']}\t{r['sha256']}\n".encode('utf-8'))
    return {'path': str(root), 'files': len(rows), 'directories': dirs, 'bytes': total, 'tree_sha256': sig.hexdigest(), 'entries': rows}

def save_plan():
    CLOSEOUT.mkdir(parents=True, exist_ok=True)
    assert not PLAN.exists(), 'content inventory already exists; inspect before replacing'
    records = []
    for root in ROOTS:
        rec = inventory(root)
        archive = CLOSEOUT / (root.name + '.jsonl.gz')
        with gzip.open(archive, 'wt', encoding='utf-8', newline='\n', compresslevel=9) as z:
            for r in rec['entries']:
                z.write(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n')
        raw = archive.read_bytes()
        rec['inventory_file'] = str(archive)
        rec['inventory_file_bytes'] = len(raw)
        rec['inventory_file_sha256'] = hashlib.sha256(raw).hexdigest()
        rec.pop('entries')
        records.append(rec)
    plan = {'status': 'CONTENT_INVENTORY_READY', 'action': 'os_recycle_only', 'targets': records, 'protected_output': _ptp_config.value('input_7458ee6924'), 'skill_case': _ptp_config.value('input_8179ecb7c2'), 'permanent_delete_allowed': False, 'quota_change_allowed': False}
    PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps({'status': plan['status'], 'targets': [{k: v for k, v in r.items() if k not in ['inventory_file', 'inventory_file_sha256']} for r in records], 'inventory_files': [{'path': r['inventory_file'], 'bytes': r['inventory_file_bytes'], 'sha256': r['inventory_file_sha256']} for r in records]}, ensure_ascii=False, indent=2))

def verify_payloads():
    plan = json.loads(PLAN.read_text('utf-8-sig'))
    receipts = json.loads((CLOSEOUT / 'recycle-receipts.json').read_text('utf-8-sig'))
    if receipts.get('status') != 'RECYCLED_AND_VERIFIED':
        raise RuntimeError('Recycle script did not report complete verified operation')
    moved = {r['original_path']: r for r in receipts['items']}
    for t in plan['targets']:
        if t['path'] not in moved:
            raise RuntimeError(f"missing receipt: {t['path']}")
        receipt = moved[t['path']]
        meta = Path(receipt['metadata'])
        payload = Path(receipt['payload'])
        if not meta.is_file() or not payload.exists():
            raise RuntimeError(f"missing recycle receipt/payload: {t['path']}")
        blob = Path(t['inventory_file']).read_bytes()
        if hashlib.sha256(blob).hexdigest() != t['inventory_file_sha256']:
            raise RuntimeError('pre-recycle inventory archive changed')
        expected = {}
        with gzip.open(t['inventory_file'], 'rt', encoding='utf-8') as z:
            for line in z:
                r = json.loads(line)
                expected[r['path']] = (r['bytes'], r['sha256'])
        actual = {}
        dirs = 0
        total = 0
        for current, dn, fn in os.walk(payload, topdown=True, followlinks=False):
            cur = Path(current)
            dn.sort()
            fn.sort()
            for d in list(dn):
                p = cur / d
                s = p.lstat()
                if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
                    raise RuntimeError(f'recycled reparse dir: {p}')
                dirs += 1
            for name in fn:
                p = cur / name
                s = p.lstat()
                if not stat.S_ISREG(s.st_mode):
                    raise RuntimeError(f'recycled non-file: {p}')
                rel = p.relative_to(payload).as_posix()
                actual[rel] = (s.st_size, sha(p))
                total += s.st_size
        if actual != expected:
            raise RuntimeError(f"recycled tree differs by paths/sizes/hashes: {t['path']}")
        if len(actual) != t['files'] or dirs != t['directories'] or total != t['bytes']:
            raise RuntimeError(f"recycled tree counts differ: {t['path']}")
        print(f"VERIFIED {t['path']} files={len(actual)} dirs={dirs} bytes={total} payload={payload}")
    print('All recycled payload files match their pre-move path, size and SHA-256 inventories.')
p = argparse.ArgumentParser()
p.add_argument('mode', choices=['plan', 'verify'])
a = p.parse_args()
if a.mode == 'plan':
    save_plan()
else:
    verify_payloads()
