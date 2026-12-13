"""Replace only the 18 font members in the verified v0.1.1 CPK."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import time
from hyakki_intake import WORK, REPORT, load_cpk, progress, save_json, sha256
import hyakki_build_cpk as builder
ROOT = WORK / 'build_v0_1_2'
SOURCE = WORK / 'build/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
TARGET = ROOT / 'replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
builder.PACKED = ROOT / 'packed_fonts'

def main():
    fonts = json.loads((ROOT / 'chillround_font_build_proof.json').read_text('utf-8'))['fonts']
    assert len(fonts) == 18
    if TARGET.exists():
        raise FileExistsError(TARGET)
    builder.PACKED.mkdir(exist_ok=True)
    proofs = []
    last = time.monotonic()
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(builder.pack_member, (row['member_id'], row['path'])) for row in fonts]
        for future in as_completed(futures):
            proofs.append(future.result())
            print('Compressed and independently decompressed', len(proofs), '/18', flush=True)
            if time.monotonic() - last > 120:
                progress(f'寒蝉全圆FNT压缩/独立解压完成{len(proofs)}/18。')
                last = time.monotonic()
    helper = load_cpk()
    source_bytes = SOURCE.read_bytes()
    old_proof = json.loads((REPORT / 'cpk_rebuild_proof_v0.1.1.json').read_text('utf-8'))
    assert sha256(source_bytes) == old_proof['target_sha256']
    archive = helper.CPK(str(SOURCE))
    h = archive.hdr
    by_id = {entry['id']: entry for entry in archive.entries}
    font_ids = {row['member_id'] for row in fonts}
    assert font_ids == set(range(5016, 5034))
    free = builder.merge_regions(((by_id[member]['offset'], helper.align(by_id[member]['offset'] + by_id[member]['FileSize'], 2048)) for member in font_ids))
    untouched = [entry for entry in archive.entries if entry['id'] not in font_ids]
    assert all((end <= entry['offset'] or start >= entry['offset'] + entry['FileSize'] for start, end in free for entry in untouched))
    append = h['EtocOffset']
    ledger = []
    for row in sorted(proofs, key=lambda x: (-x['packed_size'], x['id'])):
        size = helper.align(row['packed_size'], 2048)
        candidates = [(end - start, n) for n, (start, end) in enumerate(free) if end - start >= size]
        if candidates:
            _, n = min(candidates)
            offset = free[n][0]
            free[n][0] += size
        else:
            offset = append
            append += size
        old = by_id[row['id']]
        ledger.append({**row, 'name': old['name'], 'old_offset': old['offset'], 'offset': offset, 'old_packed_size': old['FileSize'], 'old_raw_size': old['ExtractSize']})
    etoc = max(append, h['EtocOffset'])
    suffix = source_bytes[h['EtocOffset']:]
    out = bytearray(source_bytes[:h['EtocOffset']])
    out.extend(bytes(etoc - len(out)))
    out.extend(suffix)
    for row in ledger:
        packed = Path(row['packed_path']).read_bytes()
        out[row['offset']:row['offset'] + len(packed)] = packed
    target_by_id = {row['id']: row for row in ledger}
    toc_changes = []
    for index, entry in enumerate(archive.entries):
        if entry['id'] in font_ids:
            row = target_by_id[entry['id']]
            toc_changes.extend([(index, 'FileSize', entry['FileSize'], row['packed_size']), (index, 'ExtractSize', entry['ExtractSize'], row['raw_size']), (index, 'FileOffset', archive.toc.rows[index]['FileOffset'], row['offset'] - h['TocOffset'])])
    start, size = (h['TocOffset'], h['TocSize'])
    out[start:start + size] = builder.edit_utf(source_bytes[start:start + size], toc_changes)
    raw_sum = sum((target_by_id[e['id']]['raw_size'] if e['id'] in font_ids else e['ExtractSize'] for e in archive.entries))
    packed_sum = sum((target_by_id[e['id']]['packed_size'] if e['id'] in font_ids else e['FileSize'] for e in archive.entries))
    out[:h['TocOffset']] = builder.edit_utf(source_bytes[:h['TocOffset']], [(0, 'EtocOffset', h['EtocOffset'], etoc), (0, 'ContentSize', h['ContentSize'], etoc - h['ContentOffset']), (0, 'EnabledPackedSize', h['EnabledPackedSize'], 2 * raw_sum), (0, 'EnabledDataSize', h['EnabledDataSize'], raw_sum + packed_sum)])
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(out)
    readback = helper.CPK(str(TARGET))
    assert len(readback.entries) == len(archive.entries) == 5077
    spans, untouched_count = ([], 0)
    for new, old in zip(readback.entries, archive.entries):
        assert (new['id'], new['name']) == (old['id'], old['name'])
        spans.append((new['offset'], new['offset'] + new['FileSize']))
        if new['id'] in font_ids:
            assert sha256(readback.raw(new)) == target_by_id[new['id']]['raw_sha256']
        else:
            assert new == old
            assert out[new['offset']:new['offset'] + new['FileSize']] == source_bytes[old['offset']:old['offset'] + old['FileSize']]
            untouched_count += 1
    spans.sort()
    assert all((a[1] <= b[0] for a, b in zip(spans, spans[1:])))
    for name in ('Itoc', 'Gtoc'):
        offset, size = (h[name + 'Offset'], h[name + 'Size'])
        assert out[offset:offset + size] == source_bytes[offset:offset + size]
    assert out[etoc:] == suffix
    result = {'status': 'PASS', 'baseline_version': '0.1.1', 'version': '0.1.2', 'source_sha256': sha256(source_bytes), 'target_sha256': sha256(out), 'source_size': len(source_bytes), 'target_size': len(out), 'members': ledger, 'modified_members_relative_to_baseline': 18, 'total_members': 5077, 'unchanged_members_relative_to_baseline': untouched_count, 'all_non_font_members_packed_bytes_and_offsets_exact': True, 'itoc_gtoc_etoc_payload_preserved': True, 'all_font_members_independently_decompressed': True, 'scripts_nameplates_choices_and_114_images_unchanged': True, 'no_overlapping_members': True, 'remaining_reclaimed_bytes': sum((end - start for start, end in free)), 'runtime_tested': False}
    save_json(ROOT / 'cpk_rebuild_proof_v0.1.2.json', result)
    save_json(REPORT / 'cpk_rebuild_proof_v0.1.2.json', result)
    archive.f.close()
    readback.f.close()
    progress(f'v0.1.2 CPK已重建：仅替换18份寒蝉FNT，相对v0.1.1的其余{untouched_count}个资源打包字节/偏移完全一致；全部替换字库独立解压通过。')
    print(json.dumps({k: result[k] for k in ('status', 'source_size', 'target_size', 'target_sha256', 'modified_members_relative_to_baseline')}, indent=2))
if __name__ == '__main__':
    main()
