"""Freeze Chinese wording before independent soft-wrap work; no runtime files written."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter, defaultdict
import json
import re
import sqlite3
import zipfile
from continue_intake import W, ROOT, PATCH, PREFIX, save, sha, progress
NAME_SUPPLEMENTS = _ptp_config.value('name_supplements_654a1580a2')
MACRO_REPAIRS = _ptp_config.value('macro_repairs_b8b8735b9c')
ALBUM_TITLES = _ptp_config.value('album_titles_fca7c9501c')
LOCAL_NAMES = _ptp_config.value('local_names_2a94a8241d')
NATIVE_EDITS = _ptp_config.value('native_edits_c0da89270d')

def norm(s):
    for a, b in {'/last_name/': '関口', '/first_name/': 'マユ', '/pet_name/': 'ロビン'}.items():
        s = s.replace(a, b)
    return re.sub('\\s+', '', s)

def main():
    baseline = [json.loads(line) for line in (W / 'baseline_text.jsonl').read_text('utf8').splitlines()]
    macro = re.compile('/(?:first_name|last_name|pet_name)/')
    ledger = []
    frozen = []
    for row in baseline:
        r = dict(row)
        key = (r['member'].split('/')[-1], r['row'])
        before = r['target']
        reason = None
        if r['kind'] == 'nameplate' and before in NAME_SUPPLEMENTS:
            r['target'] = NAME_SUPPLEMENTS[before]
            reason = 'Previously untranslated display name/table entry; numeric speaker identity retained.'
        if key in MACRO_REPAIRS:
            r['target'] = MACRO_REPAIRS[key]
            reason = 'Context reviewed: recover source dynamic-name token count/order; retain dynamic substitutions.'
        if r['target'] != before:
            ledger.append(dict(member=r['member'], row=r['row'], field=r['field'], japanese=r['source'], baseline=before, target=r['target'], provenance='direct-current-model-supplement', reason=reason))
        assert macro.findall(r['source']) == macro.findall(r['target']), key
        r['frozen_sha256'] = sha(r['target'].encode())
        frozen.append(r)
    dest = W / 'reviewed_text_frozen.jsonl'
    assert not dest.exists(), 'Inspect existing wording freeze before retry.'
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in frozen)), 'utf8')
    con = sqlite3.connect((W / 'db/translation.sqlite').as_uri() + '?mode=ro', uri=True)
    exact = defaultdict(list)
    normalized = defaultdict(list)
    for i, source, target in con.execute('select id,source,machineTrans from artificialtrans order by id'):
        tr = json.loads(target or '{}').get('rengong')
        if tr:
            exact[source].append((i, tr))
            normalized[norm(source)].append((i, tr))
    lines = (W / 'extracted_japanese.txt').read_text('utf-8-sig').splitlines()
    context = []
    ambiguous = []
    for i, s in enumerate(lines):
        candidates = exact.get(s) or normalized.get(norm(s))
        assert candidates, (i, s)
        if s not in exact:
            context.append(dict(line=i + 1, previous=lines[max(0, i - 1)], source=s, next=lines[min(len(lines) - 1, i + 1)], candidates=candidates, review='Whitespace/default-name difference; same statement with surrounding script context retained.'))
        if len({v for _, v in candidates}) > 1:
            ambiguous.append(dict(line=i + 1, source=s, candidates=candidates))
    save(W / 'normalized_database_context_review.json', context)
    save(W / 'database_ambiguous_candidates.json', ambiguous)
    csv_edits = []

    def add(member, row, field, source, target, reason):
        if source != target:
            csv_edits.append(dict(member=member, row=row, field=field, source=source, target=target, provenance='direct-current-model-supplement', reason=reason))
    rel = 'Data/StreamingAssets/album_data.csv'
    rows = [r.split(',') for r in (ROOT / rel).read_text('utf-8-sig').splitlines()]
    label = _ptp_config.value('label_05cd48d3b7')
    for i, r in enumerate(rows[1:], 2):
        assert int(r[0]) == i - 1 and len(r) == 10
        add(rel, i, 1, r[1], label[r[1]], 'Album display label; IDs, image/item paths and layout flag unchanged.')
        add(rel, i, 3, r[3], ALBUM_TITLES[i - 2], 'Album Japanese-language title omitted in old patch.')
        text = r[5]
        for jp, cn in label.items():
            text = text.replace(jp, cn)
        text = text.replace(_ptp_config.value('original_text_1ca5ad994b'), _ptp_config.value('replacement_text_7cae284aae')).replace('本編', '本篇')
        add(rel, i, 5, r[5], text, 'Album Japanese description; English-language fields unchanged.')
    rel = 'Data/StreamingAssets/localize_name.csv'
    rows = [r.split(',') for r in (ROOT / rel).read_text('utf-8-sig').splitlines()]
    for i, r in enumerate(rows[1:], 2):
        index = int(r[0])
        target = LOCAL_NAMES[index] if index < len(LOCAL_NAMES) else {90: '你', 98: '旁白', 99: '？？？'}[index]
        add(rel, i, 1, r[1], target, 'Numeric-ID localization name table; display column only, including dormant template entries.')
    rel = 'Data/StreamingAssets/localize.csv'
    with zipfile.ZipFile(PATCH) as z:
        rows = [r.split(',') for r in z.read(PREFIX + rel).decode('utf-8-sig').splitlines()]
        assert rows[25][0] == '25' and rows[25][1] == '第{0}话 Prem.'
        add(rel, 26, 1, rows[25][1], '第{0}话 特别篇', 'Previously English abbreviation in Japanese menu; placeholder preserved.')
    native = []
    candidates = json.loads((W / 'metadata_japanese_xrefs.json').read_text('utf8'))
    by_index = {r['index']: r for r in candidates}
    for index, (source, target) in NATIVE_EDITS.items():
        row = by_index[index]
        assert row['source'] == source and row['current'] == source
        native.append(dict(index=index, source=source, target=target, references=row['references'], provenance='direct-current-model-supplement', reason='Visible fallback/category/ending label; retain existing initialized literal index.'))
    save(W / 'supplement_ledger.json', dict(scenario=ledger, csv=csv_edits, metadata=native, donor_provenance='Supplied database declares unproofread machine translation. Baseline wording retained outside documented supplements; no claim of full literary proofreading.', translation_api_called=False))
    summary = dict(frozen_fields=len(frozen), frozen_sha256=sha(dest.read_bytes()), scenario_changed=len(ledger), scenario_change_reasons=dict(Counter((r['reason'] for r in ledger))), csv_supplements=len(csv_edits), native_supplements=len(native), normalized_contexts=len(context), ambiguous_donor_candidates=len(ambiguous), macro_repairs=len(MACRO_REPAIRS), remaining_kana_fields=[r for r in frozen if re.search('[ぁ-ヺ]', r['target'])])
    save(W / 'wording_freeze_summary.json', summary)
    print(json.dumps({k: v for k, v in summary.items() if k != 'remaining_kana_fields'}, ensure_ascii=False, indent=2))
    progress(f'补译措辞已单独冻结：{len(ledger)}个脚本物理字段、{len(csv_edits)}个界面表字段、{len(native)}个原生可见后备文字；13处动态姓名已按原文顺序恢复。接下来只调整软换行，逐字段检查正文不变。')
if __name__ == '__main__':
    main()
