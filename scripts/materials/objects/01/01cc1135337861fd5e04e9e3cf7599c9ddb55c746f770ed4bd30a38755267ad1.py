raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from project import *
data = load(WORK / 'typed_resources.json')
for label in ('original', 'baseline'):
    d = data[label]
    print(label, 'refs', dict(Counter(((r['tree']['m_FontData']['m_Font']['m_FileID'], r['tree']['m_FontData']['m_Font']['m_PathID']) for r in d['font_consumers']))))
    print('body', d['font_consumers'][0].keys())
    for r in d['font_consumers']:
        if r.get('gameobject') in ('Text_Message', 'Text_Name'):
            print(r['file'], r['id'], r['gameobject'], r['tree'])
    print('effects', dict(Counter(((str(r['tree']['m_EffectColor']), str(r['tree']['m_EffectDistance'])) for r in d['effects']))))
    print('effect owners', [(r['file'], r['id'], r.get('gameobject'), r['tree']['m_Script']) for r in d['effects']])
print('db', data['database']['rows'])
