"""Freeze auxiliary wording, then add only measured semantic soft line breaks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re
import sys
import UnityPy
from PIL import ImageFont
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from prepare_release_text import path_get, path_set
from inspect_baseline import progress
from reflow_release import FONT, CLOSE, OPEN
TOKEN = re.compile('<[^>]+>|㌣|㌫|㍊|…+|—+|.', re.S)
PARAGRAPH = re.compile('((?:\\r?\\n){2,})')
SIZE, WIDTH = (51, 1554.0)

def main():
    face = ImageFont.truetype(str(FONT), SIZE)

    @lru_cache(None)
    def width(token):
        if token in '㌣㌫㍊':
            return face.getlength('国' * 5)
        if token.startswith('<'):
            assert re.fullmatch('</?(?:color|b|i)(?:=[^>]+)?>', token), token
            return 0.0
        return sum((face.getlength(c) for c in token))

    def kind(tokens, i):
        if i == len(tokens):
            return 'end'
        left = ''.join((t for t in tokens[:i] if not t.startswith('<')))
        right = ''.join((t for t in tokens[i:] if not t.startswith('<')))
        if not left or not right or right[0] in CLOSE or (left[-1] in OPEN):
            return None
        core = left.rstrip('」』】”’）)')
        if core.endswith(('。', '，', ',', '.')):
            return 'major'
        if core.endswith(('？', '！', '；', '：', '、', '?', '!', ';', ':')):
            return 'secondary'
        if core.endswith(('…', '—')) and right.startswith(('但是', '可是', '不过', '所以', '因为', '原来', '难道')):
            return 'pause'
        return None

    def wrap(text, key, override):
        tokens = TOKEN.findall(text)
        assert ''.join(tokens) == text
        widths = [width(t) for t in tokens]
        if len(re.sub('<[^>]+>', '', text)) <= 15:
            return (text, 'short')
        sums = [0.0]
        for value in widths:
            sums.append(sums[-1] + value)
        kinds = {i: kind(tokens, i) for i in range(1, len(tokens) + 1)}
        if key in override:
            target = override[key]
            assert target.replace('\n', '') == text, key
            assert all((sum((width(t) for t in TOKEN.findall(line))) <= WIDTH + 0.01 for line in target.split('\n'))), key
            return (target, 'reviewed_phrase')
        for allowed, mode in (({'major', 'end'}, 'major'), ({'major', 'secondary', 'end'}, 'secondary'), ({'major', 'secondary', 'pause', 'end'}, 'pause')):
            candidates = [i for i in kinds if kinds[i] in allowed]

            @lru_cache(None)
            def visit(start):
                if start == len(tokens):
                    return (0, ())
                choices = []
                for end in candidates:
                    if end <= start:
                        continue
                    length = sums[end] - sums[start]
                    if length > WIDTH + 0.01:
                        break
                    if end < len(tokens) and (length < SIZE * 5 or sums[-1] - sums[end] < SIZE * 5):
                        continue
                    rest = visit(end)
                    if rest is None:
                        continue
                    penalty = {'major': -2, 'secondary': 0, 'pause': 1, 'end': 0}[kinds[end]]
                    choices.append((rest[0] + penalty, (end,) + rest[1]))
                return min(choices, key=lambda v: (v[0], len(v[1]), tuple((-n for n in v[1])))) if choices else None
            result = visit(0)
            if result is not None:
                ends = result[1]
                return ('\n'.join((''.join(tokens[a:b]) for a, b in zip((0,) + ends[:-1], ends))), mode)
        return (None, 'needs_phrase')
    plans = json.loads((WORK / 'reports/supplement_final_frozen.json').read_text(encoding='utf-8'))
    lookup = {(r['bundle'], r['file'], r['id'], tuple(r['path'])): r for r in plans}
    override_path = WORK / 'reports/late_phrase_overrides.json'
    overrides = json.loads(override_path.read_text(encoding='utf-8')) if override_path.exists() else {}
    env = UnityPy.load(str(WORK / 'baseline/Data/data.unity3d'))
    review, ledger, stats, title_overflow = ([], [], Counter(), [])
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        if asset.m_Name not in ('MythologyMonologue', 'dictionary'):
            continue
        original = json.loads(asset.m_Script, strict=False)
        tree = json.loads(asset.m_Script, strict=False)
        for row in plans:
            if row['bundle'] == 'Data/data.unity3d' and row['file'] == obj.assets_file.name and (row['id'] == obj.path_id):
                path_set(tree, row['path'], row['target'])
        assert isinstance(tree, dict) and isinstance(tree['data'], list)
        for i, entry in enumerate(tree['data']):
            for field, frozen in entry.items():
                if not isinstance(frozen, str):
                    continue
                identity = ('Data/data.unity3d', obj.assets_file.name, obj.path_id, ('data', i, field))
                if field in ('name', 'title'):
                    font = ImageFont.truetype(str(FONT), 60 if asset.m_Name == 'MythologyMonologue' else 60)
                    if sum((font.getlength(c) for c in frozen)) > (1156.25 if asset.m_Name == 'MythologyMonologue' else 830.0):
                        title_overflow.append({'asset': asset.m_Name, 'id': obj.path_id, 'index': i, 'field': field, 'text': frozen})
                if field not in ('text', 'body', 'description'):
                    continue
                pieces = PARAGRAPH.split(frozen)
                output = []
                for paragraph, piece in enumerate(pieces):
                    if paragraph % 2:
                        output.append(piece)
                        continue
                    text = piece.replace('\r', '').replace('\n', '')
                    key = f'{obj.assets_file.name}:{obj.path_id}:{i}:{field}:{paragraph // 2}'
                    if not text:
                        output.append(piece)
                        continue
                    target, mode = wrap(text, key, overrides)
                    if target is None:
                        review.append({'key': key, 'asset': asset.m_Name, 'text': text, 'width': sum((width(t) for t in TOKEN.findall(text)))})
                        target = text
                    stats[mode] += 1
                    output.append(target.replace('\n', '\r\n'))
                target = ''.join(output)
                assert target.replace('\r', '').replace('\n', '') == frozen.replace('\r', '').replace('\n', '')
                assert re.findall('[㌣㌫㍊]', target) == re.findall('[㌣㌫㍊]', frozen)
                assert PARAGRAPH.findall(target) == PARAGRAPH.findall(frozen)
                if target == frozen:
                    continue
                ledger.append({'bundle': identity[0], 'file': identity[1], 'id': identity[2], 'asset': asset.m_Name, 'path': list(identity[3]), 'frozen': frozen, 'target': target})
                if identity in lookup:
                    lookup[identity]['target'] = target
                    lookup[identity]['provenance'] += '；正文先冻结后仅调整软换行'
                else:
                    row = {'bundle': identity[0], 'file': identity[1], 'id': identity[2], 'asset': asset.m_Name, 'kind': 'json', 'path': list(identity[3]), 'source': original['data'][i][field], 'current': original['data'][i][field], 'target': target, 'provenance': '保留基准汉化措辞；仅按原生1554宽/51px滚动正文调整软换行'}
                    plans.append(row)
                    lookup[identity] = row
    for name, value in (('supplement_final_layout.json', plans), ('late_layout_review.json', review), ('late_layout_ledger.json', ledger), ('late_titles_overflow.json', title_overflow)):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'paragraphs': dict(stats), 'phrase_review': len(review), 'title_review': len(title_overflow), 'changed_fields': len(ledger)}, ensure_ascii=False))
    for row in review:
        print(row['key'], row['text'])
    for row in title_overflow:
        print('TITLE', row)
    progress(f'独白/词典滚动正文按原生1554宽、51px完成语义排版初筛；待逐条短语复核{len(review)}段，标题复核{len(title_overflow)}项。')
if __name__ == '__main__':
    main()
