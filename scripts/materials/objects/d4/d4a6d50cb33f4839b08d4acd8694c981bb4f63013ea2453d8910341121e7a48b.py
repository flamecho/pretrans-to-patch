"""Write only reviewed display cells and soft line markers into the baseline."""
from collections import Counter, defaultdict
import time
from project import *
from stcm_typed_rewrite import rewrite, verify
from build_bws_patch import CPK
from cpk_stream_repack import repack
OUTPUT = WORK / 'candidate_v2'

def page_key(row):
    return (row['archive'], row['file'], row['version'], tuple(row['fields']))

def story_targets():
    plans = {page_key(r): r for r in load(WORK / 'layout/page_plans.json')}
    targets = defaultdict(dict)
    conflicts = []
    applied = []
    for page in load(WORK / 'baseline_audit/pages.json'):
        if page['kind'] != 'B':
            continue
        for version in page['versions']:
            key = (page['archive'], page['file'], version['version'], tuple((p['field'] for p in version['pieces'])))
            row = plans[key]
            text = row['text']
            cuts = {b['offset'] for b in row['breaks']}
            assert row['wrapped'].replace('#n', '') == text
            offset = 0
            pieces = []
            for piece in version['pieces']:
                old = piece['target']
                plain = unmark(old)
                end = offset + len(plain)
                local = sorted((c - offset for c in cuts if offset < c <= end))
                chunks = []
                at = 0
                for cut in local:
                    chunks.append(plain[at:cut] + '#n')
                    at = cut
                chunks.append(plain[at:])
                formatted = ''.join(chunks)
                marker = next((m for m in MARKERS if old.startswith(m)), '')
                assert old == marker + plain, (key, old)
                target = marker + formatted
                assert flat(target) == old
                file_targets = targets[page['archive'], page['file']]
                if piece['field'] in file_targets and file_targets[piece['field']] != target:
                    conflicts.append({'key': key, 'field': piece['field'], 'a': file_targets[piece['field']], 'b': target})
                file_targets[piece['field']] = target
                pieces.append(target)
                offset = end
            assert offset == len(text)
            assert ''.join((unmark(t) for t in pieces)) == row['wrapped']
            applied.append(dict(row, field_texts=pieces))
    save(WORK / 'layout/shared_field_conflicts.json', conflicts)
    if conflicts:
        raise ValueError(('Shared field layout conflicts', len(conflicts)))
    save(WORK / 'layout/applied_pages.json', applied)
    return targets

def main():
    targets = story_targets()
    replacements = defaultdict(dict)
    stats = Counter()
    proof = []
    last = time.monotonic()
    for identity in load(WORK / 'baseline_audit/script_identity.json'):
        archive, file = (identity['archive'], identity['file'])
        before = (WORK / 'baseline/scripts' / archive / file).read_bytes()
        assert sha(before) == identity['baseline_sha256']
        wanted = {f: t for f, t in targets[archive, file].items() if literal(before, f) != t}
        if wanted:
            after, info = rewrite(before, wanted)
            actual, check = verify(before, after, wanted)
            assert actual == wanted
            out = OUTPUT / 'scripts' / archive / file
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(after)
            replacements[archive + '.CPK'][file] = out
            stats['changed_scripts'] += 1
            stats['changed_fields'] += len(wanted)
            proof.append(dict(archive=archive, file=file, sha256=sha(after), source_sha256=sha(before), **check))
        stats['scripts_checked'] += 1
        if time.monotonic() - last > 140:
            progress(f"剧情脚本仅软换行回写并逆验证 {stats['scripts_checked']}/289；原指令、语音、分支与页界保持。")
            last = time.monotonic()
    save(OUTPUT / 'script_proof.json', {'counts': dict(stats), 'files': proof, 'runtime_tested': False})
    table_edits = load(WORK / 'text/table_edits_final.json')
    by_file = defaultdict(dict)
    for selector, text in table_edits.items():
        file, row, col = selector.rsplit(':', 2)
        by_file[file][int(row), int(col)] = text
    archive = CPK(str(BASE / 'SYSTEM.CPK'))
    gbnl = font_helper('gbnl64_footer')
    table_proof = []
    try:
        entries = {e['name']: e for e in archive.entries}
        for file, edits in by_file.items():
            before = archive.raw(entries[file])
            after = gbnl.rewrite(before, edits)
            original = gbnl.read(before)
            parsed = gbnl.read(after)
            rowbytes = bytearray(after[:original['header'][6] * original['header'][7]])
            for row, col in edits:
                at = row * original['header'][7] + col
                rowbytes[at:at + 8] = before[at:at + 8]
            assert rowbytes == before[:len(rowbytes)]
            for old, new in zip(original['values'], parsed['values'], strict=True):
                assert new['text'] == edits.get((old['row'], old['column']), old['text'])
            path = OUTPUT / 'system' / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(after)
            replacements['SYSTEM.CPK'][file] = path
            table_proof.append({'file': file, 'cells': len(edits), 'source_sha256': sha(before), 'sha256': sha(after), 'unselected_row_bytes_unchanged': True})
    finally:
        archive.f.close()
    for name in ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu'):
        assert load((WORK / 'fonts_full' / name).with_suffix('.proof.json'))['ready']
        replacements['SYSTEM.CPK']['WINDOW/FONT/' + name] = WORK / 'fonts_full' / name
    save(OUTPUT / 'table_proof.json', table_proof)
    save(OUTPUT / 'replacements.json', {a: {n: str(p) for n, p in m.items()} for a, m in replacements.items()})
    cpkproof = {}
    for name, edits in sorted(replacements.items()):
        output = OUTPUT / 'payload' / PREFIX / name
        output.parent.mkdir(parents=True, exist_ok=True)
        cpkproof[name] = repack(BASE / name, output, edits)
        progress(f"{name}已重建并独立比较压缩成员：更新{cpkproof[name]['updated']}项，其余{cpkproof[name]['unchanged_packed_members']}项原压缩字节一致。")
    save(OUTPUT / 'cpk_proof.json', cpkproof)
if __name__ == '__main__':
    main()
