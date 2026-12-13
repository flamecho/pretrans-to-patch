raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import sys, json, re, math
from pathlib import Path
from collections import Counter
from functools import lru_cache
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path[:0] = [str(W / 'pydeps'), str(W.parent), _ptp_config.value('input_9d34920303'), _ptp_config.value('input_3b01782915'), _ptp_config.value('input_b7a1733f29')]
import build_revision as b
from cpk import CPK
import jieba
jieba.setLogLevel(40)
TOKEN = re.compile('#n|#[A-Za-z]+\\[[^\\]]*\\]|[^\\x00]', re.S)
OPEN = set('「『（《【“‘([{')
CLOSE = set('，。！？；：、」』）》】）…—―”’,.!?;:)]}')
MAJOR = set('。，，！？!?')
SECOND = set('；：、;:')
TRUE_KANA = re.compile('[\\u3041-\\u3096\\u30a1-\\u30fa\\u30fd-\\u30ff]')
PROTECTED = set(_ptp_config.value('text_data_5cec7b3f08').split())
PROTECTED.update(_ptp_config.value('text_data_a72d67573a').split())
for member in ('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'):
    for r in b.read_glossary((W / 'baseline/members' / member).read_bytes()):
        if len(r['term']) >= 2 and (not b.KANA.search(r['term'])):
            PROTECTED.add(r['term'])
for term in PROTECTED:
    jieba.add_word(term, 1000000)
system = CPK(str(W / 'baseline/SYSTEM.cpk'))
try:
    fe = next((e for e in system.entries if e['name'].lower().endswith('msgfont.ffu')))
    font = b.read_uf(system.raw(fe))
finally:
    system.f.close()

def tokenize(text):
    return TOKEN.findall(text.replace('#n', ''))

def plan(text, limit=1560, dictionary=False, maxrows=3, override=None):
    flat = text.replace('#n', '')
    ts = tokenize(text)
    N = len(ts)
    if not flat or flat in ('＠', '<pb>'):
        return (text, [])
    if override is not None:
        assert override.replace('#n', '') == flat
        return (override, ['manual'])
    widths = [b.line_width(t, font, dictionary) for t in ts]
    cw = [0]
    for x in widths:
        cw.append(cw[-1] + x)
    positions = [0]
    for t in ts:
        positions.append(positions[-1] + len(t))
    visible = b.MACRO.sub('', flat)
    forbid = set()
    for term in PROTECTED:
        for m in re.finditer(re.escape(term), flat):
            forbid.update(range(m.start() + 1, m.end()))
    segends = set()
    for _, start, end in jieba.tokenize(flat):
        segends.add(end)

    def cutkind(i):
        if i == N:
            return 0
        if positions[i] in forbid:
            return None
        prev, nxt = (ts[i - 1], ts[i])
        if nxt in CLOSE or nxt in '·・' or prev in OPEN or (prev in '·・'):
            return None
        if prev.startswith('#'):
            return None
        if re.fullmatch('[A-Za-z0-9_·]+', prev) and re.fullmatch('[A-Za-z0-9_·]+', nxt):
            return None
        if prev in MAJOR:
            return 1
        if prev in SECOND:
            return 2
        if prev in '…—―' or nxt in '…—―':
            return 3 if not prev == nxt else None
        if prev in '」』）》】）”’' and i >= 2 and (ts[i - 2] in MAJOR):
            return 1
        if positions[i] in segends:
            return 4
        return None
    kinds = {i: cutkind(i) for i in range(1, N + 1)}
    if cw[-1] <= limit + 1e-06:
        if len(visible) <= 15:
            return (flat, [])
        candidates = [i for i in range(1, N) if kinds[i] == 1 and len(b.MACRO.sub('', ''.join(ts[:i]))) >= 5 and (len(b.MACRO.sub('', ''.join(ts[i:]))) >= 5)]
        strong = [i for i in candidates if ts[i - 1] in '。！？!?']
        selected = []
        for i in strong + [i for i in candidates if i not in strong]:
            cuts = sorted(selected + [i])
            bounds = [0] + cuts + [N]
            if len(cuts) >= maxrows:
                continue
            if any((len(b.MACRO.sub('', ''.join(ts[a:z]))) < 5 for a, z in zip(bounds, bounds[1:]))):
                continue
            selected = cuts
        return ('#n'.join((''.join(ts[a:z]) for a, z in zip([0] + selected, selected + [N]))), [kinds[i] for i in selected])

    @lru_cache(None)
    def solve(start, left):
        if start == N:
            return ((0, 0, 0, 0, 0, 0), ())
        if not left:
            return None
        best = None
        for stop in range(start + 1, N + 1):
            if cw[stop] - cw[start] > limit + 1e-06:
                break
            kind = kinds[stop]
            if kind is None:
                continue
            segment = b.MACRO.sub('', ''.join(ts[start:stop]))
            if not any((c.isalnum() for c in segment)) and any((c.isalnum() for c in visible)):
                continue
            tail = solve(stop, left - 1)
            if tail is None:
                continue
            score, cuts = tail
            short = int(len(segment) < 5)
            own = (int(kind == 4), short, int(kind == 3), int(kind == 2), -int(kind == 1), 1)
            total = tuple((a + c for a, c in zip(score, own)))
            key = (total, -stop)
            if best is None or key < best[0]:
                best = (key, (total, (stop,) + cuts))
        return None if best is None else best[1]
    got = solve(0, maxrows)
    if got is None:
        return (None, [])
    cuts = list(got[1])
    out = '#n'.join((''.join(ts[a:z]) for a, z in zip([0] + cuts[:-1], cuts)))
    assert out.replace('#n', '') == flat
    return (out, [kinds[i] for i in cuts[:-1]])

def main():
    rows = json.loads((W / 'dialogue_inventory.json').read_text(encoding='utf-8'))
    overrides = json.loads((W / 'overrides.json').read_text(encoding='utf-8')) if (W / 'overrides.json').exists() else {}
    changes = []
    fallback = []
    failed = []
    stats = Counter()
    hist = Counter()
    maxwidth = 0
    for r in rows:
        text = r['text']
        key = r['member'] + '|' + str(r['id'])
        if TRUE_KANA.search(text) or text in ('＠', '<pb>'):
            stats['excluded_nonlocalised_or_hard_marker'] += 1
            continue
        out, ks = plan(text, override=overrides.get(key))
        stats['dialogue_evaluated'] += 1
        if out is None:
            failed.append(r)
            continue
        assert out.replace('#n', '') == text.replace('#n', '')
        assert all((b.line_width(x, font) <= 1560 + 1e-06 for x in out.split('#n'))), (key, out, [b.line_width(x, font) for x in out.split('#n')])
        maxwidth = max(maxwidth, max((b.line_width(x, font) for x in out.split('#n'))))
        hist[out.count('#n') + 1] += 1
        if out != text:
            changes.append(dict(**r, after=out, kinds=ks))
        if any((isinstance(k, int) and k >= 3 for k in ks)):
            fallback.append(dict(**r, after=out, kinds=ks))
        stats.update(('cut_' + str(k) for k in ks))
    for member in ('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'):
        for r in b.read_glossary((W / 'baseline/members' / member).read_bytes()):
            text = r['definition']
            key = member + '|' + str(r['id'])
            if not text or b.KANA.search(text):
                continue
            out, ks = plan(text, 776, True, 16, overrides.get(key))
            stats['glossary_evaluated'] += 1
            rec = dict(member=member, id=r['id'], index=r['index'], text=text, after=out, kinds=ks, field='definition')
            if out is None:
                failed.append(rec)
                continue
            if out != text:
                changes.append(rec)
            if any((isinstance(k, int) and k >= 3 for k in ks)):
                fallback.append(rec)
    result = dict(stats=dict(stats), changed=len(changes), fallback=len(fallback), failed=len(failed), dialogue_lines=dict(hist), maxwidth=maxwidth)
    for name, value in [('wrap_plan.json', changes), ('fallback_review.json', fallback), ('unresolved.json', failed), ('plan_stats.json', result)]:
        (W / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    review = []
    for i, r in enumerate(fallback):
        review.append(f"{i}: {r['member']}|{r['id']}\nOLD {r['text']}\nNEW {r['after']}")
    (W / 'fallback_review.txt').write_text('\n\n'.join(review), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    print('UNRESOLVED', json.dumps(failed[:20], ensure_ascii=False))
if __name__ == '__main__':
    main()
