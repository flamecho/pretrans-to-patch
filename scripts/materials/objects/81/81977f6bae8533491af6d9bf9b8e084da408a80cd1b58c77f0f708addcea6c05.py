"""Explicit bilingual term ranges; unresolved/ambiguous ranges fail closed."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import collections
import json
import re
from project import ROOT, load, save, log
from build_translation_audit import norm
PRIOR = ROOT.parent / _ptp_config.value('input_c368f33399')
WAIT_PREFIXES = _ptp_config.value('wait_prefixes_7b5468329d')

def main():
    aliases = collections.defaultdict(set)
    provenance = collections.defaultdict(set)

    def add(source, target, evidence):
        if not source or not target:
            return
        aliases[norm(source)].add(target)
        provenance[norm(source), target].add(evidence)
    records = [json.loads(s) for s in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf-8').splitlines()]
    for row in records:
        if row['kind'] == 'managed:dictionary':
            match = re.match('^【([^】]+)】', row['target'])
            add(row['word']['value'], match[1], 'current_FD_glossary_title')
        elif row['kind'] == 'nameplate':
            add(row['source'], row['target'], 'current_FD_nameplate')
    for row in load(PRIOR / 'inline_alignment.json'):
        for pair in row['pairs']:
            add(pair['source'], pair['target'], 'read_only_prior_reviewed_bilingual_pair')
    for line in (PRIOR / 'inline_aliases_reviewed.tsv').read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        source, targets = line.split('\t', 1)
        for target in targets.split('|'):
            add(source, target, 'read_only_prior_reviewed_alias')
    extra = ROOT / 'translation/inline_aliases_fd_reviewed.tsv'
    if extra.exists():
        for line in extra.read_text(encoding='utf-8-sig').splitlines():
            if line.strip():
                source, targets = line.split('\t', 1)
                for target in targets.split('|'):
                    add(source, target, 'current_model_context_review')
    out, pending = ([], [])
    overrides_path = ROOT / 'translation/inline_range_overrides.json'
    overrides = load(overrides_path) if overrides_path.exists() else []
    for row in load(ROOT / 'extract/inline_structure.json'):
        record = records[row['record']]
        row['target'] = record['target']
        mapped = {}
        for pair in row['pairs']:
            a, b = (pair['source_start'], pair['source_end'])
            source = pair['source']
            override = next((x for x in overrides if x['source'] == row['source'] and x['target'] == row['target'] and (x['term'] == source) and (x['source_start'] == a)), None)
            if override:
                start, end, evidence = (override['start'], override['end'], 'current_model_exact_context_range_review')
                assert row['target'][start:end] == override['selected']
            elif a == 0 and b == len(row['source']):
                start, end, evidence = (0, len(row['target']), 'entire_body_span')
            else:
                candidates = set(aliases[norm(source)])
                candidates.add(source)
                hits = []
                for candidate in candidates:
                    for match in re.finditer(re.escape(candidate), row['target']):
                        hits.append((match.start(), match.end(), candidate))
                hits = [hit for hit in hits if not any((other[0] <= hit[0] and hit[1] <= other[1] and (len(other[2]) > len(hit[2])) for other in hits))]
                hits = sorted(set(hits))
                if len(hits) == 1:
                    start, end, selected = hits[0]
                    evidence = sorted(provenance[norm(source), selected]) or ['identical_visible_term']
                else:
                    source_hits = list(re.finditer(re.escape(source), row['source']))
                    target_texts = {hit[2] for hit in hits}
                    source_index = next((i for i, hit in enumerate(source_hits) if hit.start() == a and hit.end() == b), None)
                    if len(target_texts) == 1 and len(source_hits) == len(hits) and (source_index is not None):
                        start, end, selected = hits[source_index]
                        evidence = 'equal_source_target_occurrence_order'
                    else:
                        pending.append({'record': row['record'], 'term': source, 'kind': pair['name'], 'source': row['source'], 'target': row['target'], 'source_start': a, 'source_end': b, 'hits': hits})
                        continue
            pair.update(target_start=start, target_end=end, target=row['target'][start:end], evidence=evidence)
            if pair['start_event'] is not None:
                mapped[pair['start_event']] = start
            if pair['end_event'] is not None:
                mapped[pair['end_event']] = end
        for i, event in enumerate(row['events']):
            if event['name'] == 'wait':
                prefix = WAIT_PREFIXES[row['source'], event['source_pos']]
                assert row['target'].startswith(prefix), (row['record'], prefix, row['target'])
                mapped[i] = len(prefix)
        row['event_target_positions'] = {str(k): v for k, v in mapped.items()}
        if len(mapped) == len(row['events']):
            positions = [mapped[i] for i in range(len(row['events']))]
            if positions != sorted(positions):
                pending.append({'record': row['record'], 'reason': 'tag_order_conflict', 'source': row['source'], 'target': row['target'], 'positions': positions})
            else:
                out.append(row)
    save(ROOT / 'translation/inline_alignment.json', out)
    save(ROOT / 'translation/inline_alignment_pending.json', pending)
    print('aligned', len(out), 'pending', len(pending), 'unique pending terms', len({x.get('term') for x in pending}))
    for row in pending[:70]:
        print(row)
    log(f'内联中文词位已对齐{len(out)}页，尚有{len(pending)}处需语境复核；22条定时等待按明确对应中文分句保留，不移动到整段开头或结尾。')
if __name__ == '__main__':
    main()
