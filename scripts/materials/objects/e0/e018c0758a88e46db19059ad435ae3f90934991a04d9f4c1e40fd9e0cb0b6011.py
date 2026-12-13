"""Narrow last-extent growth, with explicit ISO9660 metadata and raw-byte proof."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
WORK = Path(__file__).resolve().parent.parent
SECTOR = 2048

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def iso_inventory(path):
    descriptors = []
    files = {}
    directories = {}
    with Path(path).open('rb') as stream:
        for sector in range(16, 64):
            stream.seek(sector * SECTOR)
            raw = stream.read(SECTOR)
            assert raw[1:6] == b'CD001' and raw[6] == 1
            kind = raw[0]
            descriptors.append(dict(type=kind, offset=sector * SECTOR))
            assert kind in (1, 255), ('unsupported volume descriptor', kind)
            if kind == 1:
                assert struct.unpack_from('<H', raw, 128)[0] == struct.unpack_from('>H', raw, 130)[0] == SECTOR
                volume = struct.unpack_from('<I', raw, 80)[0]
                assert volume == struct.unpack_from('>I', raw, 84)[0]
                assert volume * SECTOR == Path(path).stat().st_size
                root = raw[156:190]
            if kind == 255:
                break
        assert len([d for d in descriptors if d['type'] == 1]) == 1
        seen = set()

        def descend(record, prefix):
            lba = struct.unpack_from('<I', record, 2)[0]
            size = struct.unpack_from('<I', record, 10)[0]
            assert lba == struct.unpack_from('>I', record, 6)[0] and size == struct.unpack_from('>I', record, 14)[0]
            assert (lba, size) not in seen
            seen.add((lba, size))
            directories[prefix] = dict(lba=lba, size=size)
            stream.seek(lba * SECTOR)
            data = stream.read(size)
            offset = 0
            while offset < len(data):
                length = data[offset]
                if not length:
                    offset = (offset // SECTOR + 1) * SECTOR
                    continue
                entry = data[offset:offset + length]
                assert len(entry) == length and length >= 34
                name = entry[33:33 + entry[32]]
                if name not in (b'\x00', b'\x01'):
                    label = name.decode('ascii').split(';')[0]
                    full = (prefix + '/' + label).lstrip('/')
                    at = lba * SECTOR + offset
                    extent = struct.unpack_from('<I', entry, 2)[0]
                    count = struct.unpack_from('<I', entry, 10)[0]
                    assert extent == struct.unpack_from('>I', entry, 6)[0] and count == struct.unpack_from('>I', entry, 14)[0]
                    assert not entry[1] and (not entry[26]) and (not entry[27]) and (not entry[25] & 128)
                    if entry[25] & 2:
                        descend(entry, full)
                    else:
                        assert full not in files
                        files[full] = dict(lba=extent, size=count, record_offset=at, flags=entry[25])
                offset += length
        descend(root, '')
    return dict(descriptors=descriptors, files=files, directories=directories, volume_sectors=volume)

def create_plan():
    intake = json.loads((WORK / 'reports/iso_inventory.json').read_text('utf-8'))
    source = Path(intake['source'])
    assert sha(source) == intake['sha256']
    inventory = iso_inventory(source)
    entries = inventory['files']
    install = entries['PSP_GAME/INSDIR/INSTALL.DNS']
    assert (install['lba'], install['size']) == (658880, 126614784)
    end = install['lba'] * SECTOR + install['size']
    assert all((e['lba'] * SECTOR + e['size'] <= install['lba'] * SECTOR for k, e in entries.items() if k != 'PSP_GAME/INSDIR/INSTALL.DNS'))
    new_pgd = WORK / 'build/INSTALL.rebuilt.DNS'
    output_size = (install['lba'] * SECTOR + new_pgd.stat().st_size + SECTOR - 1) // SECTOR * SECTOR
    edits = []

    def edit(at, raw, label):
        with source.open('rb') as stream:
            stream.seek(at)
            before = stream.read(len(raw))
        assert before != raw
        edits.append(dict(offset=at, length=len(raw), original_hex=before.hex(), replacement_hex=raw.hex(), label=label))
    for desc in inventory['descriptors']:
        if desc['type'] == 1:
            count = output_size // SECTOR
            edit(desc['offset'] + 80, struct.pack('<I', count) + struct.pack('>I', count), 'volume sectors, both endian copies')
    size = new_pgd.stat().st_size
    edit(install['record_offset'] + 10, struct.pack('<I', size) + struct.pack('>I', size), 'INSTALL.DNS length, both endian copies')
    replacements = []
    for name, relative in [('PSP_GAME/SYSDIR/EBOOT.BIN', 'build/EBOOT.v100.BIN'), ('PSP_GAME/USRDIR/data/jis2ucs.bin', 'build/iso_members/data/jis2ucs.bin'), ('PSP_GAME/USRDIR/data/ucs2jis.bin', 'build/iso_members/data/ucs2jis.bin'), ('PSP_GAME/INSDIR/INSTALL.DNS', 'build/INSTALL.rebuilt.DNS')]:
        e = entries[name]
        path = WORK / relative
        if not name.endswith('INSTALL.DNS'):
            assert path.stat().st_size == e['size']
        replacements.append(dict(member=name, offset=e['lba'] * SECTOR, original_length=e['size'], length=path.stat().st_size, path=relative, sha256=sha(path)))
    plan = dict(source=str(source), source_bytes=source.stat().st_size, source_sha256=intake['sha256'], target_bytes=output_size, original_tail_padding=source.stat().st_size - end, descriptor_inventory=inventory['descriptors'], metadata_edits=edits, replacements=replacements, strategy='Extend only the final INSTALL.DNS extent; preserve every other file LBA.', runtime_tested=False)
    (WORK / 'reports/iso_patch_plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    return plan

def build_reference(plan):
    target = WORK / 'build/reference_patched_v100.iso'
    assert not target.exists()
    shutil.copyfile(plan['source'], target)
    with target.open('r+b') as stream:
        stream.truncate(plan['target_bytes'])
        for edit in plan['metadata_edits']:
            stream.seek(edit['offset'])
            assert stream.read(edit['length']) == bytes.fromhex(edit['original_hex'])
            stream.seek(edit['offset'])
            stream.write(bytes.fromhex(edit['replacement_hex']))
        for row in plan['replacements']:
            stream.seek(row['offset'])
            with (WORK / row['path']).open('rb') as payload:
                shutil.copyfileobj(payload, stream)
    proof = verify_iso(plan, target)
    return proof

def verify_iso(plan, target):
    old = iso_inventory(plan['source'])
    new = iso_inventory(target)
    names = {r['member'] for r in plan['replacements']}
    assert old['files'].keys() == new['files'].keys()
    with Path(plan['source']).open('rb') as a, Path(target).open('rb') as b:
        file_proofs = []
        for name, entry in old['files'].items():
            later = new['files'][name]
            assert entry['lba'] == later['lba'] and entry['record_offset'] == later['record_offset']
            if name not in names:
                assert entry == later
                a.seek(entry['lba'] * SECTOR)
                b.seek(later['lba'] * SECTOR)
                digest = hashlib.sha256()
                remain = entry['size']
                while remain:
                    n = min(remain, 1024 * 1024)
                    x = a.read(n)
                    y = b.read(n)
                    assert x == y, name
                    digest.update(x)
                    remain -= n
                file_proofs.append(dict(member=name, unchanged=True, lba=entry['lba'], sha256=digest.hexdigest()))
        for row in plan['replacements']:
            entry = new['files'][row['member']]
            assert entry['size'] == row['length']
            b.seek(row['offset'])
            assert hashlib.sha256(b.read(row['length'])).hexdigest() == row['sha256']
        ranges = sorted([(r['offset'], r['offset'] + r['length']) for r in plan['metadata_edits'] + plan['replacements']])
        cursor = 0
        unchanged = 0
        for start, end in ranges + [(plan['source_bytes'], plan['source_bytes'])]:
            if start < cursor:
                continue
            a.seek(cursor)
            b.seek(cursor)
            remain = min(start, plan['source_bytes']) - cursor
            while remain > 0:
                n = min(remain, 4 * 1024 * 1024)
                assert a.read(n) == b.read(n), cursor
                cursor += n
                remain -= n
                unchanged += n
            cursor = end
        last = max((r['offset'] + r['length'] for r in plan['replacements']))
        b.seek(last)
        assert not any(b.read())
    proof = dict(target=str(target), bytes=Path(target).stat().st_size, sha256=sha(target), raw_bytes_outside_allowed_changes_exact=True, unchanged_raw_bytes=unchanged, metadata_edit_count=len(plan['metadata_edits']), file_count=len(old['files']), untouched_files=file_proofs, all_lbas_preserved=True, volume_and_directory_endian_copies=True, runtime_tested=False)
    return proof
if __name__ == '__main__':
    plan = create_plan()
    proof = build_reference(plan)
    (WORK / 'reports/iso_reference_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in proof.items() if k != 'untouched_files'}, ensure_ascii=False, indent=2))
