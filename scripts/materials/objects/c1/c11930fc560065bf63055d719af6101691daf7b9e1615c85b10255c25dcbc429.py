"""Independent final-ZIP readback, native resource checks and overlay simulation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_right
from collections import Counter, defaultdict
import shutil
import struct
import time
import zipfile
from project import *
from package_release import ARCHIVE, EXEFS
from build_bws_patch import CPK
from cpk_stream_repack import verify as verify_cpk, file_sha
from stcm_typed_rewrite import verify as verify_stcm
from gstl_native import read as read_gstl

def restore_ips(original, ips):
    assert ips[:5] == b'PATCH' and ips[-3:] == b'EOF'
    output = bytearray(original)
    cursor = 5
    last = 0
    while cursor < len(ips) - 3:
        at = int.from_bytes(ips[cursor:cursor + 3], 'big') - 256
        n = int.from_bytes(ips[cursor + 3:cursor + 5], 'big')
        cursor += 5
        assert n > 0 and last <= at and (at + n <= len(original))
        output[at:at + n] = ips[cursor:cursor + n]
        cursor += n
        last = at + n
    assert cursor == len(ips) - 3
    return bytes(output)

def main():
    pending = load(WORK / 'release_pending.json')
    assert str(ARCHIVE) == pending['archive'] and file_sha(ARCHIVE) == pending['sha256']
    readback = WORK / 'readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as z:
        names = z.namelist()
        assert len(names) == len(set(names))
        assert z.testzip() is None
        assert all(('/../' not in '/' + n + '/' and (not n.startswith(('/', '\\'))) and ('\\' not in n) for n in names))
        sums = {}
        for line in z.read('SHA256SUMS.txt').decode().splitlines():
            digest, name = line.split('  ', 1)
            assert name not in sums
            sums[name] = digest
        assert set(sums) == set(names) - {'SHA256SUMS.txt'}
        for name, digest in sums.items():
            assert sha(z.read(name)) == digest
        runtime = {n for n in names if n.startswith('atmosphere/')}
        assert runtime == set(pending['payloads']) and len(runtime) == 4
        for name in runtime:
            with z.open(name) as src, (readback / Path(name).name).open('wb') as out:
                shutil.copyfileobj(src, out)
            assert file_sha(readback / Path(name).name) == pending['payloads'][name]
    native = load(WORK / 'native_v101/proof.json')
    image = restore_ips((WORK / 'main.flat').read_bytes(), (readback / (BUILD_ID + '.ips')).read_bytes())
    assert sha(image) == native['patched_sha256']
    assert not native['auto_wrap'] and native['marker_cleanup']
    for row in native['translations']:
        at = row['offset']
        assert image[at:image.index(0, at)].decode() == row['target']
    edits_by_script = defaultdict(dict)
    for row in load(WORK / 'layout/applied_pages.json'):
        for field, text in zip(row['fields'], row['field_texts'], strict=True):
            assert edits_by_script[row['archive'], row['file']].setdefault(field, text) == text
    all_values = {}
    stats = Counter()
    proofs = []
    last = time.monotonic()
    for archive_name in ('STORY_01', 'STORY_02'):
        archive = CPK(str(readback / (archive_name + '.CPK')))
        try:
            for e in archive.entries:
                if not e['name'].endswith('.DAT'):
                    continue
                key = (archive_name, e['name'])
                before = (WORK / 'baseline/scripts' / archive_name / e['name']).read_bytes()
                after = archive.raw(e)
                wanted = {f: t for f, t in edits_by_script[key].items() if literal(before, f) != t}
                if wanted:
                    actual, checked = verify_stcm(before, after, wanted)
                    assert actual == wanted
                    stats['changed_scripts'] += 1
                    stats['changed_fields'] += len(wanted)
                else:
                    assert after == before
                commands, _ = layout(before, 2)
                newcmds, _ = layout(after, 2)
                owner_map = dict(zip(commands, newcmds))
                starts = list(commands)
                field_map = {}
                for f, target in edits_by_script[key].items():
                    owner = starts[bisect_right(starts, f) - 1]
                    delta = 0
                    for prior in sorted((q for q in wanted if owner <= q < f)):
                        if prior >= owner + commands[owner][2]:
                            continue
                        encoded = wanted[prior].encode() + b'\x00'
                        delta += (len(encoded) + 3 & ~3) - u(before, prior + 12)
                    newfield = owner_map[owner] + f - owner + delta
                    value = literal(after, newfield)
                    assert value == target
                    assert flat(value) == literal(before, f)
                    field_map[f] = value
                all_values[key] = field_map
                stats['scripts'] += 1
                stats['commands'] += len(newcmds)
                if time.monotonic() - last > 140:
                    progress(f"最终ZIP脚本独立回读{stats['scripts']}/289：非目标字节逆验证、分支与引用保持，软换行去除后逐字一致。")
                    last = time.monotonic()
        finally:
            archive.f.close()
    for row in load(WORK / 'layout/applied_pages.json'):
        text = ''.join((unmark(all_values[row['archive'], row['file']][f]) for f in row['fields']))
        assert text == row['wrapped'] and flat(text) == row['text']
        assert CONTROL.findall(flat(text)) == row['controls']
        stats['pages'] += 1
    replacements = load(WORK / 'candidate_v2/replacements.json')
    cpk_proof = {}
    for name, items in replacements.items():
        cpk_proof[name] = verify_cpk(BASE / name, readback / name, {n: Path(p) for n, p in items.items()})
    system = CPK(str(readback / 'SYSTEM.CPK'))
    baseline = CPK(str(BASE / 'SYSTEM.CPK'))
    gbnl = font_helper('gbnl64_footer')
    try:
        old = {e['name']: e for e in baseline.entries}
        by_file = defaultdict(dict)
        for selector, target in load(WORK / 'text/table_edits_final.json').items():
            file, row, col = selector.rsplit(':', 2)
            by_file[file][int(row), int(col)] = target
        for e in system.entries:
            blob = system.raw(e)
            if e['name'] in by_file:
                original = baseline.raw(old[e['name']])
                a = gbnl.read(original)
                b = gbnl.read(blob)
                for left, right in zip(a['values'], b['values'], strict=True):
                    assert right['text'] == by_file[e['name']].get((left['row'], left['column']), left['text'])
                stats['gbnl_cells'] += len(by_file[e['name']])
            elif blob.startswith(b'GSTL'):
                assert blob == baseline.raw(old[e['name']])
                table = read_gstl(blob)
                if Path(e['name']).name not in ('strDebug.gstr', 'strTest.gstr'):
                    assert not any((KANA.search(CONTROL.sub('', r['value'])) for r in table['rows']))
                    stats['formal_gstl_values'] += len(table['rows'])
            elif e['name'].startswith('WINDOW/FONT/'):
                assert blob == (WORK / 'fonts_full' / Path(e['name']).name).read_bytes()
    finally:
        system.f.close()
        baseline.f.close()
    stage = WORK / 'overlay_simulation'
    stage.mkdir(exist_ok=True)
    overlay = []
    for name, digest in pending['payloads'].items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name.endswith('.CPK'):
            original = BASE / Path(name).name
            shutil.copyfile(original, target)
            old_hash = file_sha(target)
        else:
            old_hash = None
        shutil.copyfile(readback / Path(name).name, target)
        assert file_sha(target) == digest
        after = file_sha(target)
        if old_hash is not None:
            shutil.copyfile(original, target)
            assert file_sha(target) == old_hash
        overlay.append({'path': name, 'patched_sha256': after, 'restore_sha256': old_hash})
    result = {'status': 'final_zip_independent_readback_pass', 'archive': str(ARCHIVE), 'archive_sha256': file_sha(ARCHIVE), 'archive_bytes': ARCHIVE.stat().st_size, 'counts': dict(stats), 'cpks': cpk_proof, 'payloads': pending['payloads'], 'exact_flattened_text': True, 'dynamic_controls_and_offsets': True, 'unchanged_compressed_members': True, 'native_image_sha256': sha(image), 'overlay_simulation': overlay, 'runtime_tested': False, 'accepted': False}
    save(WORK / 'release_verification.json', result)
    progress(f"最终ZIP独立回读通过：{stats['scripts']}脚本、{stats['pages']}正文版本，新增表格{stats['gbnl_cells']}显示单元；CRC、清单、哈希、原压缩成员及隔离复制/恢复核验通过。等待最终原生回读复核结束。")
if __name__ == '__main__':
    main()
