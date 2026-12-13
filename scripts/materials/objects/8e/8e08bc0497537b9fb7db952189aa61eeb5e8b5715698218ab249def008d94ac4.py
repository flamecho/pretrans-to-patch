"""Punctuation-first Chinese soft wraps with an exact flattened-text invariant."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from functools import lru_cache
import json
import re
from continue_intake import W, save, sha, progress
from fontTools.ttLib import TTFont
import jieba
import freetype
from io import BytesIO
DEFAULTS = {'/last_name/': '关口', '/first_name/': '真由', '/pet_name/': '罗宾'}
STRESS = {'/last_name/': '霜' * 9, '/first_name/': '霜' * 9, '/pet_name/': '霜' * 10}
MACRO = re.compile('/[a-z_]+/')
OPEN = set('（「『【《〈“‘〔［([{')
CLOSE = set('，。、；：！？）》〉」』】”’〕］)]},.!?;:')
SENTENCE = set('。！？!?')
CLAUSE = set('，、；：,;:')
PAUSE = set('…—─――')

def measure_factory(path):
    font = TTFont(path)
    cmap = font.getBestCmap()
    metrics = font['hmtx'].metrics
    em = font['head'].unitsPerEm
    face = freetype.Face(BytesIO(__import__('pathlib').Path(path).read_bytes()))
    rounded = {}

    def advance(c, size):
        key = (c, size)
        if key not in rounded:
            face.set_pixel_sizes(0, size)
            face.load_char(c, freetype.FT_LOAD_DEFAULT)
            rounded[key] = face.glyph.advance.x / 64
        return rounded[key]

    @lru_cache(None)
    def width(text, size=32, stress=False):
        text = text.replace(';', ',').replace('/,/', ';')
        for k, v in (STRESS if stress else DEFAULTS).items():
            text = text.replace(k, v)
        assert not MACRO.search(text), text
        text = ''.join((c for c in text if c not in '\t\r\n\u200b'))
        return max(sum((metrics[cmap[ord(c)]][0] for c in text)) * size / em, sum((advance(c, size) for c in text)))
    return width

def shared_measure():
    serif = measure_factory(W / 'final_font_data/Serif600.otf')
    sans = measure_factory(W / 'final_font_data/Regular.ttf')

    @lru_cache(None)
    def measure(text, size=32, stress=False):
        return max(serif(text, size, stress), sans(text, size, stress))
    return measure

def split_plan(text, measure, limit=800, *, stress=True):
    """Return whole text if it fits; otherwise use latest natural punctuation."""
    flat = text.replace('/n/', '')
    if measure(flat, 32, stress) <= limit:
        return ([flat], [])
    spans = list(jieba.tokenize(flat))
    phrases = {end for _, _, end in spans}
    atom_edges = {0, len(flat)}
    macros = {}
    i = 0
    for m in MACRO.finditer(flat):
        for p in range(i, m.start() + 1):
            atom_edges.add(p)
        atom_edges.add(m.end())
        macros[m.start()] = m.end()
        i = m.end()
    atom_edges.update(range(i, len(flat) + 1))
    for a, b in macros.items():
        atom_edges.difference_update(range(a + 1, b))
    for m in re.finditer('(?:/last_name/[·・\\u3000 ]*/first_name/|/first_name/[·・\\u3000 ]*/last_name/)', flat):
        atom_edges.difference_update(range(m.start() + 1, m.end()))

    def legal(p):
        return p in atom_edges and p > 0 and (p < len(flat)) and (flat[p] not in CLOSE) and (flat[p - 1] not in OPEN) and (not (flat[p - 1] in PAUSE and flat[p] in PAUSE))

    def priority(p):
        q = p
        while q > 0 and flat[q - 1] in CLOSE and (flat[q - 1] not in SENTENCE | CLAUSE):
            q -= 1
        c = flat[q - 1] if q else ''
        if c in SENTENCE:
            return 0
        if c in CLAUSE:
            return 1
        if c in PAUSE and (p == len(flat) or flat[p] not in PAUSE):
            return 2
        if p in phrases:
            return 3
        return None
    boundaries = {p: priority(p) for p in sorted(atom_edges) if legal(p)}
    boundaries = {p: v for p, v in boundaries.items() if v is not None}

    @lru_cache(None)
    def solve(start, remaining):
        tail = flat[start:]
        if measure(tail, 32, stress) <= limit:
            return ((0, 0, 0, 1, ()), (tail,), ())
        if remaining <= 1:
            return None
        best = None
        for end, kind in boundaries.items():
            if end <= start:
                continue
            piece = flat[start:end]
            if measure(piece, 32, stress) > limit:
                break
            shown = piece
            for k, v in DEFAULTS.items():
                shown = shown.replace(k, v)
            if len(shown.strip('「」『』（）')) < 6:
                continue
            result = solve(end, remaining - 1)
            if result is None:
                continue
            score, lines, kinds = result
            new = (score[0] + int(kind == 3), score[1] + int(kind == 2), score[2] + int(kind == 1), score[3] + 1, (-end,) + score[4])
            candidate = (new, (piece,) + lines, (kind,) + kinds)
            if best is None or candidate[0] < best[0]:
                best = candidate
        return best
    result = solve(0, 4)
    if result is None:
        raise ValueError(('No semantic plan within four rows', flat))
    return (list(result[1]), list(result[2]))

def main():
    freeze = W / 'reviewed_text_frozen.jsonl'
    assert sha(freeze.read_bytes()) == json.loads((W / 'wording_freeze_summary.json').read_text('utf8'))['frozen_sha256']
    measure = shared_measure()
    rows = [json.loads(l) for l in freeze.read_text('utf8').splitlines()]
    names = {r['target'] for r in rows if r['kind'] == 'nameplate' and (not MACRO.search(r['target']))}
    for name in names:
        jieba.add_word(name, 100000)
    for word in ['真由', '关口', '里奥', '兰斯', '迪亚', '盖伊', '芬', '林特', '托亚', '罗伊', '贾斯帕', '罗宾', '荷尔蒙', '不可思议', '情不自禁', '自言自语', '不由自主', '好不容易']:
        jieba.add_word(word, 100000)
    output = []
    audit = []
    fallback = []
    pause = []
    counts = Counter()
    errors = []
    for r in rows:
        new = dict(r)
        flat = r['target'].replace('/n/', '')
        if r['kind'] == 'body_or_title_or_prompt':
            try:
                lines, kinds = split_plan(r['target'], measure)
            except Exception as e:
                errors.append(dict(member=r['member'], row=r['row'], text=flat, error=str(e)))
                lines = [flat]
                kinds = []
            new['target'] = '/n/'.join(lines)
            assert new['target'].replace('/n/', '') == flat
            record = dict(member=r['member'], row=r['row'], field=r['field'], before=r['target'], after=new['target'], measurement='maximum across final Serif600 and Sans400, each actual hmtx and native-size FreeType rounded advances', default_widths=[round(measure(t, 32, False), 3) for t in lines], stress_widths=[round(measure(t, 32, True), 3) for t in lines], boundary_types=kinds, line_count=len(lines), evaluated_over_15=len(MACRO.sub('真由', flat)) > 15)
            if new['target'] != r['target']:
                audit.append(record)
            if 3 in kinds:
                fallback.append(record)
            if 2 in kinds:
                pause.append(record)
            counts['body_pages'] += 1
            counts['visual_lines'] += len(lines)
            counts['pages_evaluated_over_15'] += record['evaluated_over_15']
            counts['unchanged_fitting_pages'] += new['target'] == r['target']
            counts['max_rows'] = max(counts['max_rows'], len(lines))
            for kind in kinds:
                counts[{0: 'sentence_cuts', 1: 'clause_cuts', 2: 'pause_cuts', 3: 'phrase_cuts'}[kind]] += 1
        output.append(new)
    save(W / 'wrap_unresolved.json', errors)
    save(W / 'wrap_phrase_review.json', fallback)
    save(W / 'wrap_pause_review.json', pause)
    save(W / 'wrap_change_audit.json', audit)
    dest = W / 'wrapped_text_candidate.jsonl'
    assert not dest.exists(), 'Inspect existing layout candidate before another run.'
    dest.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in output)), 'utf8')
    report = dict(counts=dict(counts), changed_pages=len(audit), phrase_review_pages=len(fallback), pause_review_pages=len(pause), unresolved=len(errors), width=800, font_size=32, unit='Unity canvas text units', width_basis='MainText Serif600 and NarrationText Sans400:850; LogScrollCtrl Sans400:800. Shared explicit lines satisfy both faces with 800 limit.', stress_names={k: len(v) for k, v in STRESS.items()}, flat_text_identical=True, controls_preserved=True, frozen_sha256=sha(freeze.read_bytes()), candidate_sha256=sha(dest.read_bytes()), runtime_tested=False)
    save(W / 'layout_candidate_audit.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    progress(f'语义软换行候选完成：{len(audit)}页改变，{len(fallback)}页短语断点、{len(pause)}页停顿断点待专项复核；所有正文去软换行后与补译冻结文本一致。宽度同时满足850正文和800回看，保留32px字号。')
    assert not errors, errors[:3]
if __name__ == '__main__':
    main()
