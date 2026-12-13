"""Incremental soft-wrap/font revision over the actual delivered v1.0.1 CPKs."""
from collections import Counter, defaultdict
import time
from project import *
from stcm_typed_rewrite import rewrite, verify
from cpk_stream_repack import repack
OUTPUT = WORK / 'candidate_v102'

def page_key(row):
    return (row['archive'], row['file'], row['version'], tuple(row['fields']))

def story_targets():
    plans = {page_key(r): r for r in load(WORK / 'layout/page_plans.json')}
    targets = defaultdict(dict)
    conflicts, applied = ([], [])
    for page in load(WORK / 'baseline_audit/pages.json'):
        if page['kind'] != 'B':
            continue
        for version in page['versions']:
            key = (page['archive'], page['file'], version['version'], tuple((p['field'] for p in version['pieces'])))
            row = plans[key]
            cuts = {b['offset'] for b in row['breaks']}
            assert flat(row['wrapped']) == row['text']
            offset, pieces = (0, [])
            for piece in version['pieces']:
                old = piece['target']
                plain = flat(unmark(old))
                end = offset + len(plain)
                local = sorted((c - offset for c in cuts if offset < c <= end))
                chunks, at = ([], 0)
                for cut in local:
                    chunks.append(plain[at:cut] + '#n')
                    at = cut
                chunks.append(plain[at:])
                marker = next((m for m in MARKERS if old.startswith(m)), '')
                assert flat(old) == marker + plain
                target = marker + ''.join(chunks)
                assert flat(target) == flat(old)
                file_targets = targets[page['archive'], page['file']]
                if piece['field'] in file_targets and file_targets[piece['field']] != target:
                    conflicts.append({'key': key, 'field': piece['field']})
                file_targets[piece['field']] = target
                pieces.append(target)
                offset = end
            assert offset == len(row['text'])
            assert ''.join((unmark(t) for t in pieces)) == row['wrapped']
            applied.append(dict(row, field_texts=pieces))
    save(WORK / 'layout/shared_field_conflicts.json', conflicts)
    assert not conflicts
    save(WORK / 'layout/applied_pages.json', applied)
    return targets

def main():
    targets = story_targets()
    replacements = defaultdict(dict)
    stats, proof = (Counter(), [])
    last = time.monotonic()
    for identity in load(WORK / 'baseline_audit/script_identity.json'):
        archive, file = (identity['archive'], identity['file'])
        before = (WORK / 'baseline/scripts' / archive / file).read_bytes()
        assert sha(before) == identity['baseline_sha256']
        wanted = {f: t for f, t in targets[archive, file].items() if literal(before, f) != t}
        if wanted:
            for f, t in wanted.items():
                assert flat(t) == flat(literal(before, f))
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
            progress(f"相对v1.0.1的软换行增量回写与逆验证 {stats['scripts_checked']}/289；仅目标字符串内的#n改变。")
            last = time.monotonic()
    save(OUTPUT / 'script_proof.json', {'counts': dict(stats), 'files': proof, 'runtime_tested': False})
    for name in ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu'):
        assert load((WORK / 'fonts_full' / name).with_suffix('.proof.json'))['ready']
        replacements['SYSTEM.CPK']['WINDOW/FONT/' + name] = WORK / 'fonts_full' / name
    save(OUTPUT / 'replacements.json', {a: {n: str(p) for n, p in m.items()} for a, m in replacements.items()})
    cpkproof = {}
    for name, edits in sorted(replacements.items()):
        output = OUTPUT / 'payload' / PREFIX / name
        output.parent.mkdir(parents=True, exist_ok=True)
        cpkproof[name] = repack(BASE / name, output, edits)
        progress(f"{name}增量重建完成：更新{cpkproof[name]['updated']}项，其余{cpkproof[name]['unchanged_packed_members']}项原压缩字节一致。")
    save(OUTPUT / 'cpk_proof.json', cpkproof)
if __name__ == '__main__':
    main()
