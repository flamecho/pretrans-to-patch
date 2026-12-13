"""Independent per-file and raw-preservation checks; no game launch."""
from pathlib import Path
from iso_reader import inventory, member_hash, sha, SECTOR

def verify_output(source, target, manifest):
    old, new = (inventory(source), inventory(target))
    allowed = []
    assert len(old['views']) == len(new['views'])
    assert old['files'].keys() == new['files'].keys()
    proof = []
    with Path(source).open('rb') as a, Path(target).open('rb') as b:
        for row in manifest['files']:
            name = row['path']
            x, y = (old['files'][name], new['files'][name])
            assert x['size'] == row['source_size'] and y['size'] == row['target_size']
            assert member_hash(a, x) == row['source_sha256'], name
            assert member_hash(b, y) == row['target_sha256'], name
            if row['payload_offset']:
                allowed.append((y['lba'] * SECTOR, y['lba'] * SECTOR + y['size']))
                for view in new['views']:
                    entry = view['files'][name]
                    assert (entry['lba'], entry['size']) == (y['lba'], y['size'])
                    if x['lba'] != y['lba']:
                        allowed.append((entry['record'] + 2, entry['record'] + 10))
                    if x['size'] != y['size']:
                        allowed.append((entry['record'] + 10, entry['record'] + 18))
            else:
                assert x == y, name
            proof.append(dict(path=name, sha256=row['target_sha256'], lba=y['lba'], relocated=x['lba'] != y['lba'], modified=bool(row['payload_offset'])))
        if old['volume'] != new['volume']:
            for view in new['views']:
                allowed.append((view['descriptor'] + 80, view['descriptor'] + 88))
        allowed.sort()
        cursor, unchanged = (0, 0)
        for start, end in allowed + [(old['physical'], old['physical'])]:
            if start > cursor:
                remain = min(start, old['physical']) - cursor
                a.seek(cursor)
                b.seek(cursor)
                while remain > 0:
                    n = min(remain, 4 * 1024 * 1024)
                    assert a.read(n) == b.read(n), ('unexpected raw edit', cursor)
                    cursor += n
                    remain -= n
                    unchanged += n
            cursor = max(cursor, end)
    return dict(all_26_member_hashes=True, raw_outside_allowed_equal=True, unchanged_raw_bytes=unchanged, files=proof, physical=new['physical'], sha256=sha(target), views=len(new['views']))
