"""Second pass over measured overwidth clauses; source text is immutable."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
W = Path(__file__).resolve().parent
rows = json.loads((W / 'layout_needs_review.json').read_text('utf-8'))
phrases = json.loads((W / 'phrase_breaks.json').read_text('utf-8'))
anchors = [['我也明白了你有你自己的考量——'], ['你觉得我们是不讨制作人欢心'], ['按理说应该有和身为Substance的吉布森'], ['这布阵真tricky……'], ['总觉得我重要的部分正一点点'], ['啊啊……看不到了吗……'], ['至少要能做到说出大家Happy的话'], ['要是离开这座岛就能把来这里之后发生的种种'], ['正因为如此才有的那些出人意料的行动和发言……'], ['你难道……就是为了这个'], ['在我面前都是毫无意义的——'], ['大家修学旅行去过的充满回忆的东京塔'], ['被鬼一样表情的阳介追着跑的时候'], ['带上家人去办……'], ['踏上旅途之后和你一起看了']]
assert len(rows) == len(anchors)
decisions = []
for r, ss in zip(rows, anchors):
    points = []
    for s in ss:
        assert r['text'].count(s) == 1, (r['key'], s)
        points.append(r['text'].index(s) + len(s))
    phrases[r['key']] = sorted(set(phrases.get(r['key'], []) + points))
    decisions.append(dict(key=r['key'], text=r['text'], reviewed_phrase_anchors=ss, reason='Measured clause exceeds native width; semantic boundary, no row balancing.'))
(W / 'phrase_breaks.json').write_text(json.dumps(phrases, ensure_ascii=False, indent=2), 'utf-8')
(W / 'phrase_second_review.json').write_text(json.dumps(decisions, ensure_ascii=False, indent=2), 'utf-8')
print('Reviewed', len(decisions), 'remaining measured cases')
