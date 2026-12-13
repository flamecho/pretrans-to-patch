"""Apply individually read semantic boundary choices and audit the full corpus."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections
import hashlib
import json
import re
import sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from decisions import CUTS
from reflow_story import atom_widths, tokens, display, OPEN, CLOSE
from story_intake import SOFT
from story_ledger import macro_counts

def lines_for(row, starts):
    flat = row['flat']
    cutpositions = []
    pos = 0
    for start in starts:
        hit = flat.find(start, pos + 1)
        assert hit >= 0, (start, row['pid'], row['row'], flat)
        cutpositions.append(hit)
        pos = hit
    cutpositions = [0] + cutpositions + [len(flat)]
    return [flat[a:b] for a, b in zip(cutpositions, cutpositions[1:])]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    phrase = [json.loads(l) for l in (ROOT / 'wrap_phrase_review.jsonl').read_text('utf8').splitlines()]
    corpus = [json.loads(l) for l in (ROOT / 'story_reflowed.jsonl').read_text('utf8').splitlines()]
    geometry = json.loads((ROOT / 'font_layout/geometry.json').read_text('utf8'))
    profiles = {next((n for n in c['chain'] if n.startswith('MessageWindow'))): c for c in geometry['components'] if c['game_object'] == 'MessageText'}
    advances = json.loads((ROOT / 'font_layout/advances_30.json').read_text('utf8'))['Medium']
    overrides = []
    reviewed = []
    issues = []
    for i, row in enumerate(phrase):
        before = row['target']
        if i in CUTS:
            lines = lines_for(row, CUTS[i])
            after = '\\n'.join(lines)
        else:
            after = before
            lines = SOFT.split(after)
        if SOFT.sub('', after) != row['flat']:
            issues.append(('flatten', i))
        if len(lines) != len(row['lines']):
            issues.append(('linecount', i, len(lines), len(row['lines'])))
        if macro_counts(before) != macro_counts(after):
            issues.append(('macro', i))
        for j, line in enumerate(lines):
            text = display(line).strip()
            if j and text and (text[0] in CLOSE):
                issues.append(('line_start', i, j, text))
            if j < len(lines) - 1 and text and (text[-1] in OPEN):
                issues.append(('line_end', i, j, text))
        widths = atom_widths(tokens(after.replace('\\n', '')), profiles[row['window']], advances)
        fsize = profiles[row['window']]['font_size']
        line_widths = []
        for line in lines:
            profile = dict(profiles[row['window']])
            profile['font_size'] = fsize
            line_widths.append(sum(atom_widths(tokens(line), profile, advances)))
            for t in re.findall('<size=([^<>]+)>|</size>', line):
                fsize = float(t) if t else profiles[row['window']]['font_size']
        if max(line_widths) > profiles[row['window']]['width'] + 0.001:
            issues.append(('width', i, line_widths, profiles[row['window']]['width']))
        reason = '逐条语义审阅：在完整主谓、动宾、修饰短语、人名/作品名或标点处移行，保留显式行数和全文。' if after != before else '逐条审阅后保留：当前断点为完整短语或并列结构边界，满足原显式行数。'
        entry = dict(pid=row['pid'], sheet=row['sheet'], row=row['row'], before=before, after=after, reason=reason, window=row['window'], line_widths=line_widths, review_index=i)
        reviewed.append(entry)
        if after != before:
            overrides.append(entry)
    (HERE / 'validation_issues.json').write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding='utf8')
    if issues:
        print(json.dumps(issues, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    mapping = {(r['pid'], r['sheet'], r['row']): r['after'] for r in overrides}
    bad = []
    singleline = []
    punct = []
    for row in corpus:
        k = (row['pid'], row['sheet'], row['row'])
        target = mapping.get(k, row['target'])
        nsource = len(SOFT.split(row['source']))
        lines = SOFT.split(target)
        assert len(lines) == nsource, k
        assert macro_counts(row['source']) == macro_counts(target), k
        for j, line in enumerate(lines):
            s = display(line).strip()
            if j and s and (s[0] in CLOSE):
                bad.append(dict(key=k, kind='closing_at_start', target=target))
            if j + 1 < len(lines) and s and (s[-1] in OPEN):
                bad.append(dict(key=k, kind='opening_at_end', target=target))
        if nsource == 1 and max(row['layout']['line_widths']) > row['layout']['width']:
            assert target == row['target_flat_rich']
            singleline.append(dict(key=k, target=target, layout=row['layout']))
        elif nsource > 1 and k not in mapping and ('phrase' not in row['layout']['cut_kinds']):
            punct.append(row)
    sample = []
    for n, row in enumerate(punct):
        if n % 347 == 0 or any((t in row['target'] for t in ('<ruby=', '<size='))) or (row['layout']['window'] != 'MessageWindowNormal' and n % 17 == 0):
            sample.append(dict(pid=row['pid'], sheet=row['sheet'], row=row['row'], source=row['source'], target=row['target'], layout=row['layout']))
    (HERE / 'punctuation_sample.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in sample)), encoding='utf8')
    (HERE / 'corpus_boundary_issues.json').write_text(json.dumps(bad, ensure_ascii=False, indent=2), encoding='utf8')
    (HERE / 'native_wrap_singleline.json').write_text(json.dumps(singleline, ensure_ascii=False, indent=2), encoding='utf8')
    (HERE / 'overrides.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in overrides)), encoding='utf8')
    (HERE / 'reviewed.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in reviewed)), encoding='utf8')
    evidence = dict(status='phrase_rows_individually_read_punctuation_sample_pending', source_ledger_sha256=sha(ROOT / 'story_reflowed.jsonl'), phrase_source_sha256=sha(ROOT / 'wrap_phrase_review.jsonl'), phrase_rows_reviewed=len(reviewed), phrase_rows_changed=len(overrides), phrase_rows_retained=len(reviewed) - len(overrides), overrides_sha256=sha(HERE / 'overrides.jsonl'), corpus_entries=len(corpus), corpus_line_count_macro_punctuation_check=True, corpus_boundary_issues=len(bad), punctuation_sample_rows=len(sample), native_wrap_singleline=singleline, runtime_tested=False, scope='soft explicit breaks only; text, macros and per-entry source line counts retained', measurement='current font_layout geometry + Medium advances; default name expansion only. Dynamic longer user names retain native wrap.')
    (HERE / 'evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
