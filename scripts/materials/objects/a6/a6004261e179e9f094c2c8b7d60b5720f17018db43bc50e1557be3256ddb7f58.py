"""Lossless native page parsing, wording freeze, then measured soft LF reflow."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import UnityPy
from PIL import ImageFont
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from inspect_baseline import progress
from build_release_fonts import FONT
OUT = WORK / 'reflowed_v4'
MACRO = re.compile('\\[(?:主人公氏名|主人公苗字|主人公愛称|主人公)\\]')
CONTROL = re.compile('^\\s*(?:\\[[^\\]]*\\]|【[^】]{1,60}】|@[A-Za-z_].*|\\*.*|;//.*)\\s*$')
TOKEN = re.compile('\\[(?:主人公氏名|主人公苗字|主人公愛称|主人公)\\]|<[^>]+>|……+|——+|.')
CLOSE = '，。？！；：、,.!?;:…—）)]｝}》〉」』】”’～'
OPEN = '（([｛{《〈「『【“‘'
WIDTH = 1410.0
SIZE = 36.0
MAX_ROWS = 3

def pages(text):
    """Yield either exact non-body lines or one native contiguous body group."""
    buf = []
    for raw in text.splitlines(keepends=True):
        body = raw.rstrip('\r\n')
        if not body.strip() or CONTROL.fullmatch(body.strip()):
            if buf:
                yield ('page', buf)
                buf = []
            yield ('control', [raw])
        else:
            buf.append(raw)
    if buf:
        yield ('page', buf)

def flat(lines):
    return ''.join((s.rstrip('\r\n') for s in lines))

def tokens_for(text):
    tokens = TOKEN.findall(text)
    assert ''.join(tokens) == text
    return tokens

def width_function():
    face = ImageFont.truetype(str(FONT), 48)

    @lru_cache(maxsize=None)
    def width(token):
        if token.startswith('[主人公'):
            return face.getlength('国' * (11 if token == '[主人公氏名]' else 5)) * SIZE / 48
        if token.startswith('<'):
            raise ValueError(f'Unreviewed rich text in narrative: {token}')
        return sum((face.getlength(ch) for ch in token)) * SIZE / 48
    return width

def boundary_kind(tokens, i):
    if i == len(tokens):
        return 'end'
    previous = tokens[i - 1]
    following = tokens[i]
    if following[0] in CLOSE or previous[-1] in OPEN:
        return None
    core = previous.rstrip('」』】”’）)')
    if not core and i > 1:
        core = tokens[i - 2].rstrip('」』】”’）)')
    if core.endswith(('。', '，', ',', '.')):
        return 'major'
    if core.endswith(('？', '！', '；', '：', '、', '?', '!', ';', ':')):
        return 'secondary'
    if core.endswith(('…', '—')) and ''.join(tokens[i:i + 4]).startswith(('但是', '可是', '不过', '所以', '因为', '原来', '难道')):
        return 'pause'
    return None

def solve(tokens, widths, allowed, phrase_positions=()):
    n = len(tokens)
    sums = [0.0]
    for w in widths:
        sums.append(sums[-1] + w)
    kinds = {i: boundary_kind(tokens, i) for i in range(1, n + 1)}
    candidates = [i for i in range(1, n + 1) if kinds[i] in allowed or i in phrase_positions or i == n]

    @lru_cache(None)
    def visit(start, left):
        if start == n:
            return (0.0, ())
        if not left:
            return None
        result = None
        for end in candidates:
            if end <= start:
                continue
            width = sums[end] - sums[start]
            if width > WIDTH + 0.01:
                break
            if end != n and (width < SIZE * 5 or sums[n] - sums[end] < SIZE * 5):
                continue
            rest = visit(end, left - 1)
            if rest is None:
                continue
            kind = kinds[end]
            penalty = {'major': -2.0, 'secondary': 0.0, 'pause': 1.0, 'end': 0.0}.get(kind, 1000.0)
            value = (rest[0] + penalty, (end,) + rest[1])
            if result is None or (value[0], len(value[1]), tuple((-v for v in value[1]))) < (result[0], len(result[1]), tuple((-v for v in result[1]))):
                result = value
        return result
    return visit(0, MAX_ROWS)

def reflow(text, width):
    tokens = tokens_for(text)
    widths = [width(t) for t in tokens]
    if sum((len(t) if not t.startswith('[主人公') else 5 for t in tokens)) <= 15:
        return (text, 'short', [])
    for allowed, kind in (({'major', 'end'}, 'major'), ({'major', 'secondary', 'end'}, 'secondary'), ({'major', 'secondary', 'pause', 'end'}, 'pause')):
        result = solve(tokens, widths, allowed)
        if result:
            ends = result[1]
            start, rows = (0, [])
            for end in ends:
                rows.append(''.join(tokens[start:end]))
                start = end
            return ('\n'.join(rows), kind, [sum(widths[a:b]) for a, b in zip((0,) + ends[:-1], ends)])
    return (None, 'needs_phrase_review', [])

def main():
    width = width_function()
    corrections = [json.loads(s) for s in (WORK / 'reports/translation_corrections.jsonl').read_text(encoding='utf-8').splitlines()]
    seen = Counter()
    ledger, review, stats = ([], [], Counter())
    from wrap_review_decisions import reviewed
    initial_review = json.loads((WORK / 'reports/wrap_phrase_review.json').read_text(encoding='utf-8')) if (WORK / 'reports/wrap_phrase_review.json').exists() else []
    review_map = {(r['bundle'], r['file'], r['id'], r['page']): i for i, r in enumerate(initial_review)}
    for name in ('scenario00', 'scenario01'):
        rel = 'Data/StreamingAssets/scenario/' + name
        env = UnityPy.load(str(WORK / 'baseline' / rel))
        for obj in env.objects:
            if obj.type.name != 'TextAsset':
                continue
            asset = obj.read()
            original = asset.m_Script
            text = original.decode('utf-8') if isinstance(original, bytes) else original
            output = []
            page_index = 0
            for kind, lines in pages(text):
                if kind == 'control':
                    output.extend(lines)
                    continue
                frozen = flat(lines)
                before = frozen
                for row in corrections:
                    if row['before'] in frozen:
                        seen[row['database_row']] += frozen.count(row['before'])
                        frozen = frozen.replace(row['before'], row['after'])
                target, mode, widths = reflow(frozen, width)
                identity = {'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'script': asset.m_Name, 'page': page_index}
                if target is None:
                    key = (rel, obj.assets_file.name, obj.path_id, page_index)
                    if key in review_map:

                        def measure_line(line):
                            return sum((width(t) for t in tokens_for(line)))
                        target, mode = reviewed(review_map[key], frozen, measure_line)
                        widths = [measure_line(s) for s in target.split('\n')]
                        assert len(widths) <= MAX_ROWS and max(widths) <= WIDTH + 0.01, (identity, widths, target)
                    else:
                        review.append({**identity, 'text': frozen})
                        target = frozen
                assert target.replace('\n', '') == frozen
                assert MACRO.findall(target) == MACRO.findall(frozen)
                ending = '\r\n' if lines[-1].endswith('\r\n') else '\n' if lines[-1].endswith('\n') else ''
                rendered = target.replace('\n', ending or '\n') + ending
                output.append(rendered)
                stats[mode] += 1
                stats['pages'] += 1
                if target != before or len(lines) > 1:
                    ledger.append({**identity, 'before': before, 'frozen': frozen, 'target': target, 'mode': mode, 'widths': widths})
                page_index += 1
            patched = ''.join(output)
            assert [r for k, ls in pages(patched) if k == 'control' for r in ls] == [r for k, ls in pages(text) if k == 'control' for r in ls]
            if patched != text:
                asset.m_Script = patched.encode('utf-8') if isinstance(original, bytes) else patched
                asset.save()
        path = OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise FileExistsError(path)
        path.write_bytes(next(iter(env.files.values())).save(packer='lz4'))
        progress(f'{name}已完成标点优先排版初筛；当前需短语边界复核{len(review)}页。')
    assert dict(seen) == {8728: 1, 24578: 1}, seen
    for name, value in [('wrap_ledger_final.json', ledger), ('wrap_unresolved_final.json', review), ('wrap_stats_final.json', dict(stats))]:
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'stats': dict(stats), 'review': len(review), 'changed': len(ledger)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
