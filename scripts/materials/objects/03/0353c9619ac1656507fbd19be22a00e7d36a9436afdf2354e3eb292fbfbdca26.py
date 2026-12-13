"""Build a reading TXT from this title's TyranoScript, using its bundled parser."""
from __future__ import annotations
import collections
import hashlib
import json
import posixpath
from pathlib import Path
import re
import sys
OUT_OF_SCOPE = {'scenario/title.ks': 'title-screen and menu flow', 'scenario/staffroll.ks': 'staff credits surface', 'scenario/movie.ks': 'video playback control; no script captions'}
UNREACHABLE_REASONS = {'scenario/16_sata/00.ks': 'empty 2-byte scenario placeholder, not called by public story list', 'scenario/first.ks': 'startup loader; outside narrative scope', 'scenario/make.ks': 'runtime/editor generation helper; not called by public story list', 'scenario/patch.ks': 'patch startup helper; not called by public story list', 'scenario/story_list_check.ks': 'route-check harness; not called by public story list', 'scenario/test.ks': 'test harness; not called by public story list', 'scenario/test_cg.ks': 'CG test harness; not called by public story list'}

def read_jsonl(path: Path):
    grouped = collections.defaultdict(list)
    for line in path.open(encoding='utf-8'):
        row = json.loads(line)
        grouped[row['member']].append(row)
    return grouped

def resolve_storage(storage: str):
    if not storage or any((marker in storage for marker in ('&', '%', '{', '}'))):
        return None
    normalized = posixpath.normpath(storage.replace('\\', '/').lstrip('/'))
    if normalized in {'', '.'} or normalized.startswith('../'):
        return None
    return 'scenario/' + normalized

def build_graph(tokens, scenario_files):
    graph = collections.defaultdict(list)
    unresolved = []
    missing = []
    external = []
    for member, rows in tokens.items():
        if not member.startswith('scenario/'):
            continue
        for row in rows:
            if row['name'] not in {'call', 'jump'}:
                continue
            storage = row.get('pm', {}).get('storage', '')
            if not storage:
                continue
            if storage.replace('\\', '/').startswith('../setting/'):
                external.append({'member': member, 'line0': row.get('line0'), 'tag': row['name'], 'storage': storage, 'classification': 'setting/system or macro dependency outside the scenario tree'})
                continue
            target = resolve_storage(storage)
            if target is None:
                unresolved.append({'member': member, 'line0': row.get('line0'), 'tag': row['name'], 'storage': storage})
                continue
            if target not in scenario_files:
                missing.append({'member': member, 'line0': row.get('line0'), 'tag': row['name'], 'storage': storage, 'target': target})
                continue
            graph[member].append({'target': target, 'tag': row['name'], 'line0': row.get('line0'), 'token_index': row['index']})
    return (graph, unresolved, missing, external)

def read_speaker_map(tokens):
    by_id = {}
    by_jname = {}
    for row in tokens.get('setting/const/chara.ks', []):
        if row['name'] != 'chara_set':
            continue
        pm = row.get('pm', {})
        if pm.get('name') and pm.get('jname'):
            by_id[pm['name']] = pm['jname']
            by_jname[pm['jname']] = pm['name']
    return (by_id, by_jname)

def display_speaker(source_name, by_id, by_jname):
    if not source_name:
        return ''
    primary, sep, alias = source_name.partition('|')
    if primary in by_id:
        return alias if sep else by_id[primary]
    if primary in by_jname:
        return alias if sep else primary
    return primary

def extract_rows(expanded_stream, tokens, scenario_files, expanded_token_ids):
    by_id, by_jname = read_speaker_map(tokens)
    records = []
    exclusions = []
    file_counts = collections.Counter()
    text_consumed = set()
    choice_ids = set()
    fallback_speakers = collections.Counter()
    dynamic_text = []
    anomalies = []
    body = []
    body_ids = []
    body_locations = []
    body_breaks = 0
    speaker_updates = []
    inline_speaker_marks = []
    body_start_speaker = ''
    body_start_speaker_source = ''
    body_start_speaker_token_id = None
    speaker_raw = ''
    speaker_display = ''
    speaker_token_id = None
    in_script = False
    macro_depth = 0
    current_member = None
    body_start_member = None
    body_members = []

    def flush(boundary):
        nonlocal body, body_ids, body_locations, body_breaks, body_start_member, body_members
        nonlocal speaker_updates, inline_speaker_marks, body_start_speaker
        nonlocal body_start_speaker_source, body_start_speaker_token_id
        nonlocal speaker_raw, speaker_display, speaker_token_id
        if body:
            value = ''.join(body)
            value_parts = []
            for index, fragment in enumerate(body):
                value_parts.extend((mark['display'] for mark in inline_speaker_marks if mark['fragment_index'] == index and mark['display']))
                value_parts.append(fragment)
            value_parts.extend((mark['display'] for mark in inline_speaker_marks if mark['fragment_index'] >= len(body) and mark['display']))
            display_value = ''.join(value_parts)
            if value and (not value.isspace()):
                has_inline_speaker = any((mark['display'] for mark in inline_speaker_marks))
                output_speaker = body_start_speaker
                record = {'kind': 'speaker_message' if output_speaker or has_inline_speaker else 'narration', 'member': body_start_member, 'source_members': list(dict.fromkeys(body_members)), 'token_ids': list(body_ids), 'source_locations': list(body_locations), 'speaker_source': body_start_speaker_source, 'speaker': output_speaker, 'speaker_token_id': body_start_speaker_token_id, 'speaker_updates': list(speaker_updates), 'inline_speaker_marks': list(inline_speaker_marks), 'text_fragments': list(body), 'r_breaks': body_breaks, 'boundary': boundary, 'reading': output_speaker + display_value}
                records.append(record)
                file_counts[body_start_member, record['kind']] += 1
                if re.search('&[A-Za-z_$]', display_value):
                    dynamic_text.append({'member': body_start_member, 'token_ids': list(body_ids), 'text': display_value, 'type': 'expression_like_text'})
            for token_id in body_ids:
                text_consumed.add(token_id)
        body = []
        body_ids = []
        body_locations = []
        body_breaks = 0
        body_start_member = None
        body_members = []
        speaker_updates = []
        inline_speaker_marks = []
        body_start_speaker = ''
        body_start_speaker_source = ''
        body_start_speaker_token_id = None
        return
    for row, call_chain in expanded_stream:
        member = row['member']
        if not member.startswith('scenario/'):
            continue
        if member in OUT_OF_SCOPE:
            if row['name'] in {'text', 'glink_ex', 'staffroll_staff', 'staffroll_group'}:
                exclusions.append({'member': member, 'token_index': row['index'], 'line0': row.get('line0'), 'tag': row['name'], 'reason': OUT_OF_SCOPE[member]})
            continue
        current_member = member
        tag = row['name']
        token_id = f"{member}:{row['index']}"
        file_counts[member, 'tokens'] += 1
        if tag == 'iscript':
            in_script = True
            continue
        if tag == 'endscript':
            in_script = False
            continue
        if in_script:
            if tag == 'text':
                exclusions.append({'member': member, 'token_index': row['index'], 'line0': row.get('line0'), 'tag': 'text', 'reason': 'Tyrano iscript JavaScript; not displayed prose'})
            continue
        if tag == 'macro':
            macro_depth += 1
            continue
        if tag == 'endmacro':
            macro_depth = max(0, macro_depth - 1)
            continue
        if macro_depth:
            if tag == 'text':
                exclusions.append({'member': member, 'token_index': row['index'], 'line0': row.get('line0'), 'tag': 'text', 'reason': 'macro definition, not a direct public dialogue call'})
            continue
        if tag == 'chara_ptext':
            new_raw = row.get('pm', {}).get('name', '')
            new_display = display_speaker(new_raw, by_id, by_jname)
            if body and new_display != speaker_display:
                inline_speaker_marks.append({'fragment_index': len(body), 'token_id': token_id, 'line0': row.get('line0'), 'source': new_raw, 'display': new_display})
            speaker_raw = new_raw
            speaker_display = new_display
            speaker_token_id = token_id
            speaker_updates.append({'token_id': token_id, 'line0': row.get('line0'), 'source': new_raw, 'display': new_display, 'after_text_started': bool(body)})
            if new_raw and new_raw.partition('|')[0] not in by_id and (new_raw.partition('|')[0] not in by_jname):
                fallback_speakers[new_display] += 1
            continue
        if tag == 'text':
            value = row.get('pm', {}).get('val', row.get('val', ''))
            if value:
                if not body:
                    body_start_member = member
                    body_start_speaker = speaker_display
                    body_start_speaker_source = speaker_raw
                    body_start_speaker_token_id = speaker_token_id
                if member not in body_members:
                    body_members.append(member)
                body.append(value)
                body_ids.append(token_id)
                body_locations.append({'member': member, 'line0': row.get('line0'), 'token_index': row['index']})
                file_counts[member, 'text_tokens'] += 1
            continue
        if tag == 'r':
            body_breaks += 1
            continue
        if tag in {'pex', 'p', 'l', 's'}:
            flush(tag)
            file_counts[member, f'boundary_{tag}'] += 1
            if tag == 'pex':
                speaker_raw = ''
                speaker_display = ''
                speaker_token_id = None
            continue
        if tag in {'cm', 'ct', 'er'}:
            flush(tag)
            speaker_raw = ''
            speaker_display = ''
            speaker_token_id = None
            continue
        if tag == 'glink_ex':
            flush('choice')
            value = row.get('pm', {}).get('text', '')
            if value:
                record = {'kind': 'choice', 'member': member, 'token_ids': [token_id], 'source_locations': [{'member': member, 'line0': row.get('line0'), 'token_index': row['index']}], 'speaker_source': '', 'speaker': '', 'speaker_token_id': None, 'text_fragments': [value], 'r_breaks': 0, 'boundary': 'glink_ex.text', 'reading': value}
                records.append(record)
                choice_ids.add(token_id)
                file_counts[member, 'choices'] += 1
                if re.search('&[A-Za-z_$]', value):
                    dynamic_text.append({'member': member, 'token_ids': [token_id], 'text': value, 'type': 'expression_like_choice'})
            continue
        if 'text' in row.get('pm', {}) and row['pm'].get('text'):
            anomalies.append({'member': member, 'token_index': row['index'], 'line0': row.get('line0'), 'reason': 'non-glink tag has a text parameter', 'tag': tag, 'text': row['pm']['text']})
    flush('end_of_expansion')
    for line_number, record in enumerate(records, 1):
        record['output_line'] = line_number
        record['id'] = f"{record['member']}:{record['kind']}:{record['token_ids'][0]}"
    text_token_ids = set()
    choice_token_ids = set()
    for member in scenario_files:
        for row in tokens.get(member, []):
            if row['name'] == 'text':
                text_token_ids.add(f"{member}:{row['index']}")
            if row['name'] == 'glink_ex':
                choice_token_ids.add(f"{member}:{row['index']}")
    eligible_text = {x for x in text_token_ids & expanded_token_ids if not any((ex.get('tag') == 'text' and f"{ex['member']}:{ex['token_index']}" == x for ex in exclusions))}
    eligible_choices = {x for x in choice_token_ids & expanded_token_ids if not any((ex.get('tag') == 'glink_ex' and f"{ex['member']}:{ex['token_index']}" == x for ex in exclusions))}
    missing_text = sorted(eligible_text - text_consumed)
    return (records, exclusions, dict(file_counts=file_counts, text_token_ids=text_token_ids, eligible_text=eligible_text, consumed_text=text_consumed, choice_token_ids=choice_token_ids, eligible_choices=eligible_choices, choice_ids=choice_ids, fallback_speakers=fallback_speakers, dynamic_text=dynamic_text, anomalies=anomalies, missing_text=missing_text))

def main():
    if len(sys.argv) != 6:
        raise SystemExit('usage: extract_tyrano.py <data-root> <tokens.jsonl> <txt> <evidence-dir> <asar-member-manifest.json>')
    data_root, tokens_path, txt_path, evidence_dir, asar_manifest = map(Path, sys.argv[1:])
    tokens = read_jsonl(tokens_path)
    scenario_files = {'scenario/' + p.relative_to(data_root / 'scenario').as_posix() for p in (data_root / 'scenario').rglob('*.ks')}
    graph, unresolved, missing, external = build_graph(tokens, scenario_files)
    expansion_events = []
    state = {'expanded_files': set(), 'active': [], 'file_order': [], 'edges': [], 'cycles': [], 'seen_token_ids': set()}

    def visit(member):
        if member in state['active']:
            state['cycles'].append({'cycle': state['active'][state['active'].index(member):] + [member]})
            return
        if member in state['expanded_files']:
            return
        state['expanded_files'].add(member)
        state['active'].append(member)
        state['file_order'].append(member)
        edges_by_index = {edge['token_index']: edge for edge in graph.get(member, [])}
        for row in tokens.get(member, []):
            edge = edges_by_index.get(row['index'])
            if edge:
                state['edges'].append({'from': member, **edge, 'call_chain': list(state['active'])})
                if edge['tag'] == 'jump' and (edge['target'] == member or edge['target'] in state['active'] or edge['target'] in state['expanded_files']):
                    continue
                yield from visit(edge['target'])
                continue
            token_id = f"{member}:{row['index']}"
            if token_id in state['seen_token_ids']:
                raise ValueError(f'duplicate parser token: {token_id}')
            state['seen_token_ids'].add(token_id)
            yield (row, list(state['active']))
        state['active'].pop()
    stream = visit('scenario/story_list.ks')
    records, exclusions, audit = extract_rows(stream, tokens, scenario_files, state['seen_token_ids'])
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    if txt_path.exists():
        raise FileExistsError(txt_path)
    output = '\ufeff' + '\n'.join((record['reading'] for record in records)) + '\n'
    encoded = output.encode('utf-8')
    txt_path.write_bytes(encoded)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with (evidence_dir / 'records.jsonl').open('x', encoding='utf-8', newline='\n') as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    (evidence_dir / 'out_of_scope_text.json').write_text(json.dumps(exclusions, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (evidence_dir / 'call_graph.json').write_text(json.dumps({'entry': 'scenario/story_list.ks', 'files_total': len(scenario_files), 'files_reachable': sorted(state['expanded_files']), 'file_order': state['file_order'], 'edges': state['edges'], 'cycles': state['cycles'], 'unresolved_storage': unresolved, 'missing_storage': missing, 'external_storage': external, 'unreachable_files': sorted(scenario_files - state['expanded_files']), 'unreachable_reasons': UNREACHABLE_REASONS, 'out_of_scope_files': OUT_OF_SCOPE}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    summary = {'title': '[JP]贄の町-いろむすび-', 'entry': 'scenario/story_list.ks', 'source_files_total': len(scenario_files), 'source_files_reachable': len(state['expanded_files']), 'expanded_file_order': state['file_order'], 'expanded_file_count': len(state['file_order']), 'out_of_scope_files': OUT_OF_SCOPE, 'unreachable_files': sorted(scenario_files - state['expanded_files']), 'storage_edges': len(state['edges']), 'call_cycles': state['cycles'], 'unresolved_storage': unresolved, 'missing_storage': missing, 'external_storage': external, 'rows': len(records), 'kind_counts': dict(collections.Counter((r['kind'] for r in records))), 'chars': sum((len(r['reading']) for r in records)), 'bytes': len(encoded), 'sha256': hashlib.sha256(encoded).hexdigest(), 'text_tokens_total': len(audit['text_token_ids']), 'text_tokens_eligible': len(audit['eligible_text']), 'text_tokens_consumed': len(audit['consumed_text']), 'text_tokens_missing': audit['missing_text'], 'choice_tokens_consumed': len(audit['choice_ids']), 'choice_tokens_eligible': len(audit['eligible_choices']), 'choice_tokens_missing': sorted(audit['eligible_choices'] - audit['choice_ids']), 'fallback_literal_speakers': dict(audit['fallback_speakers']), 'dynamic_text': audit['dynamic_text'], 'anomalies': audit['anomalies'], 'file_counts': {f'{m}|{k}': v for (m, k), v in audit['file_counts'].items()}, 'asar_member_manifest': str(asar_manifest)}
    (evidence_dir / 'extraction_audit.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (evidence_dir / 'asar_member_manifest.json').write_bytes(asar_manifest.read_bytes())
    print(json.dumps({k: v for k, v in summary.items() if k not in {'file_counts', 'expanded_file_order', 'fallback_literal_speakers', 'dynamic_text', 'anomalies', 'text_tokens_missing'}}, ensure_ascii=False, indent=2))
    print('missing_text_tokens', len(audit['missing_text']))
    print('literal_speaker_fallbacks', len(audit['fallback_speakers']))
    print('dynamic_text', len(audit['dynamic_text']))
    print('anomalies', len(audit['anomalies']))
if __name__ == '__main__':
    main()
