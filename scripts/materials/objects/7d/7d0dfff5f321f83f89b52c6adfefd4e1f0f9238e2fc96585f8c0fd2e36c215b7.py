raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import re
from collections import Counter
WORK = Path(__file__).resolve().parent
rows = [r for r in json.loads((WORK / 'text_audit/baseline_fields.json').read_text('utf-8')) if r['kind'] == 'message']
groups = []
pending = []
for r in rows:
    pending.append(r)
    if r['page_tail'] == 11:
        groups.append(pending)
        pending = []
assert not pending

def visible(s):
    s = re.sub('^@[^@]*@', '', s)
    s = re.sub('\\$\\[([^$]*)\\$/[^$]*\\$\\]', '\\1', s)
    s = re.sub('\\$K\\([^)]*\\)|\\$\\[|\\$\\]|\\$b', '', s)
    return s.replace('$(3)', '莉卡').replace('\n', '')
print('RUBY', sorted(set((m.group(0) for r in rows for m in re.finditer('\\$\\[.*?\\$\\]', r['text'])))))
print('MAX PAGE CHARS', max((sum((len(visible(r['text'])) for r in page)) for page in groups)))
print('PAGES OVER 78', sum((sum((len(visible(r['text'])) for r in page)) > 78 for page in groups)))
for page in sorted(groups, key=lambda p: sum((len(visible(r['text'])) for r in p)), reverse=True)[:12]:
    print('LONG PAGE', sum((len(visible(r['text'])) for r in page)), [(r['member'], r['instruction'], r['text']) for r in page])
