"""Freeze v1.0 game payloads; build location-independent member XOR deltas."""
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))
from build_iso_delta import SOURCE, iso_records, digest
BUILD = W / 'build_v1_1'
REPLACEMENTS = {'/PSP_GAME/SYSDIR/EBOOT.BIN': W / 'build/EBOOT.rebuilt.BIN', '/PSP_GAME/USRDIR/CPK/DATA0.CPK': W / 'build/DATA0.disc.CPK', '/PSP_GAME/INSDIR/DATA0.DNS': W / 'build/DATA0.rebuilt.DNS'}

def path_bytes(path):
    raw = path.encode('utf8')
    return struct.pack('<I', len(raw)) + raw

def main():
    old_release = json.loads((W / 'build/iso_delta_proof.json').read_text('utf8'))
    expected = {r['member']: r for r in old_release['changed_members']}
    for path, value in REPLACEMENTS.items():
        assert digest(value) == expected[path]['sha256']
        assert value.stat().st_size == expected[path]['bytes']
    records = iso_records(SOURCE)
    specs = []
    fingerprint = hashlib.sha256()
    with SOURCE.open('rb') as original:
        for path, row in sorted(records.items()):
            if row['directory']:
                continue
            original.seek(row['extent'] * 2048)
            data = original.read(row['size'])
            assert len(data) == row['size']
            before = hashlib.sha256(data).hexdigest()
            changed = path in REPLACEMENTS
            item = dict(path=path, original_bytes=row['size'], original_sha256=before, patched_bytes=REPLACEMENTS[path].stat().st_size if changed else row['size'], patched_sha256=digest(REPLACEMENTS[path]) if changed else before, changed=changed)
            specs.append(item)
            fingerprint.update(path.encode('utf8') + b'\x00' + struct.pack('<Q', len(data)) + bytes.fromhex(before))
    assert len(specs) == 19
    by_path = {r['path']: r for r in specs}
    payload = BUILD / 'members.gz'
    with payload.open('xb') as out, SOURCE.open('rb') as original:
        with gzip.GzipFile(filename='', fileobj=out, mode='wb', compresslevel=9, mtime=0) as packed:
            packed.write(b'GRCFIL01' + struct.pack('<II', 1, len(specs)))
            for row in specs:
                packed.write(path_bytes(row['path']) + struct.pack('<q', row['original_bytes']) + bytes.fromhex(row['original_sha256']))
                packed.write(struct.pack('<q', row['patched_bytes']) + bytes.fromhex(row['patched_sha256']))
            packed.write(struct.pack('<I', len(REPLACEMENTS)))
            for path in REPLACEMENTS:
                packed.write(path_bytes(path))
            for path, replacement in REPLACEMENTS.items():
                row, entry = (by_path[path], records[path])
                original.seek(entry['extent'] * 2048)
                new_hash = hashlib.sha256()
                with replacement.open('rb') as new:
                    at = 0
                    while at < row['patched_bytes']:
                        n = min(1024 * 1024, row['patched_bytes'] - at)
                        basis = original.read(min(n, max(0, row['original_bytes'] - at))).ljust(n, b'\x00')
                        target = new.read(n)
                        assert len(target) == n
                        packed.write(bytes((a ^ b for a, b in zip(basis, target))))
                        new_hash.update(target)
                        at += n
                assert new_hash.hexdigest() == row['patched_sha256']
    manifest = dict(format='GRCFIL01/GZIP', platform='PSP', title_id='ULJM05858', app_version='01.00', acceptance='Every required internal game file matches size and SHA-256', whole_ISO_size_locked=False, whole_ISO_hash_locked=False, file_positions_locked=False, timestamps_locked=False, required_internal_files=len(specs), original_game_content_fingerprint=fingerprint.hexdigest(), members=specs, patch_order=list(REPLACEMENTS), delta_bytes=payload.stat().st_size, delta_sha256=digest(payload), patched_game_payloads_identical_to_v1_0=True, runtime_tested=False)
    (BUILD / 'member_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    code = (Path(__file__).parent / 'IsoPatchMembers.cs').read_text('utf8').replace('__DELTA_HASH__', manifest['delta_sha256'])
    (BUILD / 'IsoPatchMembers.generated.cs').write_text(code, encoding='utf-8-sig')
    print(json.dumps({k: v for k, v in manifest.items() if k not in ('members', 'patch_order')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
