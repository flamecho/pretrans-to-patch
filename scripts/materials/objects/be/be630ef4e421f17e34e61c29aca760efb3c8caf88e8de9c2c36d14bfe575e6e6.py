"""Bounded read-only consumer evidence and inter-field display barriers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from inspect_native import assembly, FLAT, XREFS
from native_image import image

def main():
    pages = [json.loads(s) for s in (WORK / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')]
    files = {r['file']: r for r in json.loads((WORK / 'display_inventory/files.json').read_text('utf-8'))}
    by_file = defaultdict(list)
    for p in pages:
        by_file[p['file']].append(p)
    barriers = []
    for name, group in by_file.items():
        records = legacy.parse_stcm_commands(WORK / 'source' / name)
        starts = [r[0] for r in records]
        for p in group:
            for vi, v in enumerate(p['variants']):
                owned = [starts[bisect_right(starts, r['field']) - 1] for r in v['source_fields']]
                lo, hi = (min(owned), max(owned))
                if lo == hi:
                    continue
                hits = [r for r in records[bisect_right(starts, lo):bisect_right(starts, hi)] if r[1] == files[name]['name_op'] or any((s == 'switch' for f, s in r[4]))]
                if hits:
                    barriers.append({'file': name, 'group_index': p['group_index'], 'variant': vi, 'source': v['source'], 'target': v['text'], 'owned_commands': owned, 'barriers': [{'command': r[0], 'opcode': r[1], 'fields': r[4]} for r in hits]})
    data, relocation = image()
    strings = []
    for m in re.finditer(b'[ -~]{4,100}\\0', FLAT):
        s = m[0][:-1].decode()
        if any((t in s for t in ('Dictionary', 'font_Normal', 'dbDictionary', 'NameEntry'))):
            at = m.start()
            strings.append({'at': at, 'text': s, 'code_refs': [k for k, v in XREFS.items() if v == at]})
    report = {'inter_field_barriers': barriers, 'strings': strings, 'source_flat_sha256': sha(FLAT), 'runtime_tested': False}
    dump('native_analysis/scope_review.json', report)
    print(json.dumps(barriers, ensure_ascii=False, indent=2))
    print('barriers', len(barriers))
if __name__ == '__main__':
    main()
