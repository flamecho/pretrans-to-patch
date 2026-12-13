"""Build conservative translation candidates and expose exceptional rows."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import difflib
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scan_text import DATA, ROOT, TAG, metadata_literals, read_db
SOFT = re.compile('\\\\r\\\\n|\\\\n|\\r\\n|\\n')
SPACE = re.compile('[\\u3000\\t \\r\\n]|\\\\r\\\\n|\\\\n')
MACRO = re.compile('<param=(?:Name|familyName)>')

def norm(text):
    return SPACE.sub('', TAG.sub('', text))

def load():
    literals = metadata_literals((DATA / 'Managed/Metadata/global-metadata.dat').read_bytes())
    defaults = {'<param=Name>': literals[9926], '<param=familyName>': literals[9900]}
    story = [json.loads(s) for s in (ROOT / 'story.jsonl').read_text(encoding='utf8').splitlines()]
    db = read_db()
    exact = collections.defaultdict(list)
    clean = collections.defaultdict(list)
    for row in db:
        if row[2]:
            exact[row[1]].append(row)
            clean[norm(row[1])].append(row)
    return (story, db, defaults, exact, clean)

def candidates(row, defaults, exact, clean):
    src = row['source']
    if src in exact:
        return ('exact', exact[src])
    k = norm(src)
    if k in clean:
        return ('whitespace_style', clean[k])
    instanced = MACRO.sub(lambda m: defaults[m.group()], src)
    if norm(instanced) in clean:
        return ('default_name_candidate', clean[norm(instanced)])
    return ('unmatched', [])

def main():
    story, db, defaults, exact, clean = load()
    counts = collections.Counter()
    unresolved = []
    name_variants = []
    tag_count = collections.Counter()
    for n, row in enumerate(story):
        method, matches = candidates(row, defaults, exact, clean)
        counts[method] += 1
        if not matches:
            k = norm(MACRO.sub(lambda m: defaults[m.group()], row['source']))
            near = difflib.get_close_matches(k, clean, n=4, cutoff=0.45)
            unresolved.append(dict(**row, context=story[max(0, n - 2):n + 3], near=[dict(score=difflib.SequenceMatcher(None, k, key).ratio(), rows=clean[key]) for key in near]))
            continue
        targets = {x[2] for x in matches}
        if len(targets) != 1:
            print('AMBIGUOUS', row['pid'], row['row'], matches)
        for tag in re.findall('<[^<>]+>', row['source']):
            if not tag.startswith('<param='):
                tag_count[tag] += 1
        if '<param=familyName>' in row['source']:
            name_variants.append((row['source'], next(iter(targets))))
    report = dict(counts=counts, defaults=defaults, unmatched=unresolved, family_name_examples=name_variants[:15], rich_tags=tag_count)
    (ROOT / 'story_candidate_review.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
