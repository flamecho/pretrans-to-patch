"""Extract active baseline pages/tables and align instructions to original bytes."""
from collections import Counter, defaultdict
import struct
from project import *
from audit_beasts import PROFILE, frames
from build_bws_patch import CPK
from gstl_native import read as read_table

def main():
    approved = WORK / 'font_preview_v2/approval.json'
    if not approved.exists():
        save(approved, {'approved': True, 'user_message': '继续', 'basis': 'User continued after v2 preview approval question', 'preview_sha256': sha((WORK / 'font_preview_v2/字体十字对照_v2.png').read_bytes()), 'proof_sha256': sha((WORK / 'font_preview_v2/preview_proof.json').read_bytes())})
    progress('已收到v2字体预览继续制作指令，冻结批准样本；开始对齐现存补丁与原脚本、盘点所有活动显示表。')
    pages = []
    all_strings = []
    stats = Counter()
    issues = []
    coverage = []
    out = WORK / 'baseline/scripts'
    for section, profile in PROFILE.items():
        archive = CPK(str(BASE / (section + '.CPK')))
        try:
            for entry in archive.entries:
                relative = entry['name']
                if not relative.endswith('.DAT'):
                    continue
                patched = archive.raw(entry)
                src = WORK / 'scripts' / section / relative
                original = src.read_bytes()
                destination = out / section / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(patched)
                before, _ = layout(original, 2)
                after, _ = layout(patched, 2)
                bkeys = list(before)
                akeys = list(after)
                extra = len(akeys) - len(bkeys)
                assert extra in (0, 1), (section, relative, len(before), len(after))
                bpos = 0
                apos = 0
                mapping = {}
                inserted = []
                previous_owner = None
                while bpos < len(bkeys):
                    p, q = (bkeys[bpos], akeys[apos])
                    op, n, size = before[p]
                    newop, newn, newsize = after[q]
                    external = op >= 1073741824 or op < 4096
                    if n != newn or (external and op != newop):
                        assert extra == 1 and previous_owner is not None and (not inserted), (section, relative, p, q, op, n, newop, newn)
                        prior = akeys[apos - 1]
                        assert after[prior][:2] == after[q][:2] and newn == 1
                        inserted.append({'owner': previous_owner, 'address': q, 'field': u(patched, q + 12), 'text': literal(patched, u(patched, q + 12))})
                        apos += 1
                        continue
                    mapping[p] = q
                    previous_owner = p
                    bpos += 1
                    apos += 1
                assert apos == len(akeys) and len(inserted) == extra, (section, relative)
                fieldmap = {}
                for p, q in mapping.items():
                    op, n, _ = before[p]
                    newop, newn, _ = after[q]
                    if 4096 <= op < 1073741824:
                        assert newop == mapping.get(op, op), (section, relative, p, op, newop, mapping.get(op))
                    strings = command_strings(original, p, n)
                    newstrings = {i: (f, t) for i, f, t in command_strings(patched, q, n)}
                    for i, field, value in strings:
                        assert i in newstrings, (section, relative, p, i)
                        f, t = newstrings[i]
                        fieldmap[field] = (f, t)
                        all_strings.append({'archive': section, 'file': relative, 'owner': p, 'opcode': op, 'parameter': i, 'field': field, 'baseline_owner': q, 'baseline_field': f, 'source': value, 'target': t})
                scriptpages = frames(src, profile) if Path(relative).parent.as_posix() == 'SCRIPT' else []
                for row in scriptpages:
                    versions = []
                    for vi, records in enumerate([row['records']] + row['alternates']):
                        pieces = [{'source_field': r[0], 'field': fieldmap[r[0]][0], 'source': r[1], 'target': fieldmap[r[0]][1]} for r in records]
                        for added in inserted:
                            if any((r[4] == added['owner'] for r in records)):
                                pieces.append({'source_field': -1, 'field': added['field'], 'source': '', 'target': added['text']})
                        text = ''.join((unmark(piece['target']) for piece in pieces))
                        versions.append({'version': 'primary' if vi == 0 else 'alternate', 'pieces': pieces, 'source': ''.join((r[1] for r in records)), 'baseline_text': text})
                        stats['versions'] += 1
                        if KANA.search(CONTROL.sub('', text)):
                            issues.append({'archive': section, 'file': relative, 'kind': row['kind'], 'versions': [versions[-1]]})
                    pages.append({'archive': section, 'file': relative, 'kind': row['kind'], 'boundary': row['boundary'], 'source': row['source'], 'versions': versions})
                stats['scripts'] += 1
                stats['commands_original'] += len(before)
                stats['commands_baseline'] += len(after)
                stats['inserted_baseline_records'] += extra
                coverage.append({'archive': section, 'file': relative, 'source_sha256': sha(original), 'baseline_sha256': sha(patched), 'source_commands': len(before), 'baseline_commands': len(after), 'extra_records': inserted})
        finally:
            archive.f.close()
        progress(f"{section}现存脚本与原始指令、内部调用和字面串字段对齐完成；累计{stats['scripts']}脚本。")
    tables = []
    system = CPK(str(BASE / 'SYSTEM.CPK'))
    source = CPK(str(WORK / 'resources/SYSTEM.CPK'))
    try:
        old = {e['name']: e for e in source.entries}
        for entry in system.entries:
            data = system.raw(entry)
            if data.startswith(b'GSTL'):
                rows = read_table(data)['rows']
                prior = read_table(source.raw(old[entry['name']]))['rows']
                assert len(rows) == len(prior)
                for before, after in zip(prior, rows, strict=True):
                    assert before['key'] == after['key'] and before['id'] == after['id']
                    tables.append({'file': entry['name'], 'key': after['key'], 'id': after['id'], 'source': before['value'], 'target': after['value']})
    finally:
        system.f.close()
        source.f.close()
    save(WORK / 'baseline_audit/pages.json', pages)
    save(WORK / 'baseline_audit/all_strings.json', all_strings)
    save(WORK / 'baseline_audit/script_identity.json', coverage)
    save(WORK / 'baseline_audit/tables.json', tables)
    save(WORK / 'baseline_audit/kana_pages.json', issues)
    known = set(PROFILE['STORY_01'].values()) | set(PROFILE['STORY_02'].values()) | {82696, 86016, 213364, 210128}
    remaining = [r for r in all_strings if r['opcode'] not in known and KANA.search(r['source'])]
    save(WORK / 'baseline_audit/other_japanese_fields.json', remaining)
    save(WORK / 'baseline_audit/proof.json', {'counts': dict(stats), 'pages': len(pages), 'kind_counts': dict(Counter((r['kind'] for r in pages))), 'kana_pages': len(issues), 'tables': len(tables), 'other_japanese_fields': len(remaining), 'runtime_tested': False})
    print('SUMMARY', load(WORK / 'baseline_audit/proof.json'))
    print('TABLES', Counter((r['file'] for r in tables)))
    print('UNCLASSIFIED', [(r['archive'], r['file'], hex(r['opcode']), r['source'][:100], r['target'][:100]) for r in remaining[:50]])
if __name__ == '__main__':
    main()
