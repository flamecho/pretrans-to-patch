"""Mode5 CPK rebuild retaining unchanged packed member bytes and offsets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import struct
import time
from hyakki_intake import REPORT, WORK, load_cpk, progress, save_json, sha256
from crilayla_write import compress
CPK = load_cpk()
SOURCE = WORK / 'iso_extract/DATA0.cpk'
PACKED = WORK / 'build/packed_members'

def pack_member(job):
    member_id, path = job
    raw = Path(path).read_bytes()
    target = PACKED / f'{member_id:05d}.bin'
    proof_path = target.with_suffix('.json')
    if target.exists() and proof_path.exists():
        proof = json.loads(proof_path.read_text(encoding='utf-8'))
        packed = target.read_bytes()
        if proof['raw_sha256'] == sha256(raw) and proof['packed_sha256'] == sha256(packed):
            assert (CPK.crilayla_decompress(packed) if packed[:8] == b'CRILAYLA' else packed) == raw
            return proof
    packed = compress(raw)
    if len(packed) >= len(raw):
        packed = raw
    assert (CPK.crilayla_decompress(packed) if packed[:8] == b'CRILAYLA' else packed) == raw
    target.write_bytes(packed)
    proof = {'id': member_id, 'source_path': path, 'packed_path': str(target), 'raw_sha256': sha256(raw), 'packed_sha256': sha256(packed), 'raw_size': len(raw), 'packed_size': len(packed), 'independent_decompression_exact': True}
    save_json(proof_path, proof)
    return proof

def edit_utf(chunk, changes):
    assert chunk[:4] in {b'CPK ', b'TOC '}
    table = CPK.UTF(chunk)
    raw = bytearray(table.raw)
    encrypted = chunk[16:20] != b'@UTF'
    positions = {}
    cursor = 32
    per_row = 0
    for col in table.columns:
        cursor += 5
        if col['storage'] == CPK.STORAGE_CONST:
            positions[col['name']] = (cursor, col['type'], False)
            cursor += CPK.TYPE_SIZE[col['type']]
        elif col['storage'] == CPK.STORAGE_PERROW:
            positions[col['name']] = (per_row, col['type'], True)
            per_row += CPK.TYPE_SIZE[col['type']]
    for row_index, key, before, after in changes:
        assert table.rows[row_index][key] == before, (key, before)
        offset, kind, per_row = positions[key]
        if per_row:
            offset += table.rows_off + row_index * table.row_len
        assert kind in {0, 2, 4, 6}
        struct.pack_into({0: '>B', 2: '>H', 4: '>I', 6: '>Q'}[kind], raw, offset, after)
    encoded = CPK.utf_decrypt(raw) if encrypted else bytes(raw)
    result = chunk[:16] + encoded
    assert len(result) == len(chunk)
    parsed = CPK.UTF(result)
    for row_index, key, before, after in changes:
        assert parsed.rows[row_index][key] == after
    return result

def merge_regions(regions):
    merged = []
    for start, end in sorted(regions):
        if merged and start == merged[-1][1]:
            merged[-1][1] = end
        else:
            if merged:
                assert start >= merged[-1][1]
            merged.append([start, end])
    return merged

def main():
    assert (REPORT / 'rebuilt_script_members_proof.json').exists()
    PACKED.mkdir(exist_ok=True)
    replacements = {}
    for group in ('font_members', 'script_members'):
        for folder in (WORK / 'build' / group).iterdir():
            if not folder.is_dir():
                continue
            files = [p for p in folder.iterdir() if p.suffix.lower() in {'.fnt', '.ks', '.akb', '.csv'}]
            assert len(files) == 1
            member_id = int(folder.name)
            assert member_id not in replacements
            replacements[member_id] = str(files[0])
    image_manifest = json.loads((REPORT / '图片汉化_v0.1.1' / 'story_choice_redraw_manifest.json').read_text(encoding='utf-8'))
    image_members = []
    for row in image_manifest:
        source = Path(row['path'])
        assert source.is_file() and sha256(source.read_bytes()) == row['output_sha256']
        assert row['id'] not in replacements
        replacements[row['id']] = str(source)
        image_members.append({'id': row['id'], 'name': row['name'], 'source_sha256': row['source_sha256'], 'target_sha256': row['output_sha256']})
    assert len(image_members) == 114 and len({r['id'] for r in image_members}) == 114
    proofs = []
    last_progress = time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as executor:
        jobs = [executor.submit(pack_member, item) for item in replacements.items()]
        for future in as_completed(jobs):
            proofs.append(future.result())
            if len(proofs) % 16 == 0:
                print('Compressed and verified', len(proofs), '/', len(jobs), flush=True)
            if time.monotonic() - last_progress > 150:
                progress(f'CRILAYLA压缩及独立解压核验{len(proofs)}/{len(jobs)}个修改成员。')
                last_progress = time.monotonic()
    source_bytes = SOURCE.read_bytes()
    source = CPK.CPK(str(SOURCE))
    by_id = {entry['id']: entry for entry in source.entries}
    assert len(by_id) == 5077 and source.hdr['CpkMode'] == 5
    h = source.hdr
    free = merge_regions(((by_id[i]['offset'], CPK.align(by_id[i]['offset'] + by_id[i]['FileSize'], 2048)) for i in replacements))
    unchanged = [e for e in source.entries if e['id'] not in replacements]
    for start, end in free:
        assert all((end <= e['offset'] or start >= e['offset'] + e['FileSize'] for e in unchanged))
    append = h['EtocOffset']
    ledger = []
    for row in sorted(proofs, key=lambda p: (-p['packed_size'], p['id'])):
        size = CPK.align(row['packed_size'], 2048)
        available = [(end - start, n) for n, (start, end) in enumerate(free) if end - start >= size]
        if available:
            _, index = min(available)
            start = free[index][0]
            free[index][0] += size
        else:
            start = append
            append += size
        old = by_id[row['id']]
        ledger.append({**row, 'name': old['name'], 'old_offset': old['offset'], 'offset': start, 'old_packed_size': old['FileSize'], 'old_raw_size': old['ExtractSize']})
    etoc = max(append, h['EtocOffset'])
    suffix = source_bytes[h['EtocOffset']:]
    out = bytearray(source_bytes[:h['EtocOffset']])
    out.extend(b'\x00' * (etoc - len(out)))
    out.extend(suffix)
    for row in ledger:
        data = Path(row['packed_path']).read_bytes()
        out[row['offset']:row['offset'] + len(data)] = data
    toc_changes = []
    target_by_id = {r['id']: r for r in ledger}
    for index, entry in enumerate(source.entries):
        if entry['id'] not in replacements:
            continue
        row = target_by_id[entry['id']]
        toc_changes.extend([(index, 'FileSize', entry['FileSize'], row['packed_size']), (index, 'ExtractSize', entry['ExtractSize'], row['raw_size']), (index, 'FileOffset', source.toc.rows[index]['FileOffset'], row['offset'] - h['TocOffset'])])
    toc_start = h['TocOffset']
    out[toc_start:toc_start + h['TocSize']] = edit_utf(source_bytes[toc_start:toc_start + h['TocSize']], toc_changes)
    raw_sum = sum((target_by_id[e['id']]['raw_size'] if e['id'] in target_by_id else e['ExtractSize'] for e in source.entries))
    packed_sum = sum((target_by_id[e['id']]['packed_size'] if e['id'] in target_by_id else e['FileSize'] for e in source.entries))
    assert h['EnabledPackedSize'] == 2 * sum((e['ExtractSize'] for e in source.entries))
    assert h['EnabledDataSize'] == sum((e['ExtractSize'] + e['FileSize'] for e in source.entries))
    header_changes = [(0, 'EtocOffset', h['EtocOffset'], etoc), (0, 'ContentSize', h['ContentSize'], etoc - h['ContentOffset']), (0, 'EnabledPackedSize', h['EnabledPackedSize'], 2 * raw_sum), (0, 'EnabledDataSize', h['EnabledDataSize'], raw_sum + packed_sum)]
    out[:h['TocOffset']] = edit_utf(source_bytes[:h['TocOffset']], header_changes)
    target = WORK / 'build/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(out)
    readback = CPK.CPK(str(target))
    assert len(readback.entries) == 5077
    ranges = []
    for actual, old in zip(readback.entries, source.entries):
        assert (actual['id'], actual['name']) == (old['id'], old['name'])
        ranges.append((actual['offset'], actual['offset'] + actual['FileSize']))
        if actual['id'] in replacements:
            assert readback.raw(actual) == Path(replacements[actual['id']]).read_bytes()
        else:
            assert actual == old
            assert out[actual['offset']:actual['offset'] + actual['FileSize']] == source_bytes[old['offset']:old['offset'] + old['FileSize']]
    ranges.sort()
    assert all((a[1] <= b[0] for a, b in zip(ranges, ranges[1:])))
    for key in ('Itoc', 'Gtoc'):
        offset, size = (h[key + 'Offset'], h[key + 'Size'])
        assert out[offset:offset + size] == source_bytes[offset:offset + size]
    assert out[etoc:] == suffix
    save_json(REPORT / 'cpk_rebuild_proof_v0.1.1.json', {'source_sha256': sha256(source_bytes), 'target_sha256': sha256(out), 'source_size': len(source_bytes), 'target_size': len(out), 'grew': len(out) > len(source_bytes), 'members': ledger, 'modified_members': len(ledger), 'story_option_image_members': image_members, 'story_option_images_changed': len(image_members), 'total_members': 5077, 'unchanged_packed_bytes_and_offsets_exact': True, 'itoc_gtoc_etoc_payload_preserved': True, 'all_replacement_members_independently_decompressed': True, 'no_overlapping_members': True, 'remaining_reclaimed_bytes': sum((end - start for start, end in free)), 'runtime_tested': False})
    source.f.close()
    readback.f.close()
    progress(f'图片修订CPK Mode5已重建：{len(ledger)}/5077个成员修改，其中剧情选项图片114份；未改媒体字节与偏移保持，全部替换成员独立解压回读一致。')
    print('CPK sizes', len(source_bytes), '->', len(out), flush=True)
if __name__ == '__main__':
    main()
