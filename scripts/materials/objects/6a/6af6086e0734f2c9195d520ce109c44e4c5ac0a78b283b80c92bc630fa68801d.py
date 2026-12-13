"""Reflow owned soft markers only against the corresponding native consumers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from functools import lru_cache
import json
import re
from pathlib import Path
import jieba
from plan_script_layout import ATOM, CLOSERS, OPENERS, PUNCTUATION
from rebuild_scripts import codec
from adapters.bws_ffu_font import read_uf
HERE = Path(__file__).resolve().parent

def main():
    rows = json.loads((HERE / 'reports/table_translations_authored.json').read_text('utf-8'))
    encode, _ = codec()
    font = read_uf((HERE / 'font_ready/msgfont.ffu').read_bytes())

    def token_width(token, scale):
        if token.startswith('#'):
            return 0
        return sum((font.glyphs[font.mapping[int.from_bytes(encode(c), 'big')]][0] * 0.5 * scale for c in token))

    @lru_cache(None)
    def wrap(text, limit, scale, max_rows):
        tokens = ATOM.findall(text)
        prefix = [0.0]
        positions = [0]
        for token in tokens:
            prefix.append(prefix[-1] + token_width(token, scale))
            positions.append(positions[-1] + len(token))
        word_ends = set()
        at = 0
        for word in jieba.cut(text, HMM=False):
            at += len(word)
            word_ends.add(at)

        @lru_cache(None)
        def solve(a, line):
            if a == len(tokens):
                return ()
            if line >= max_rows:
                return None
            candidates = []
            for b in range(a + 1, len(tokens) + 1):
                if prefix[b] - prefix[a] > limit + 1e-05:
                    break
                if a and tokens[a][0] in CLOSERS or (b < len(tokens) and tokens[b - 1][-1] in OPENERS):
                    continue
                if b < len(tokens) and positions[b] not in word_ends:
                    continue
                tail = solve(b, line + 1)
                if tail is not None:
                    punctuation = tokens[b - 1][-1] in PUNCTUATION
                    if tokens[b - 1][-1] in '」』）】' and b >= 2:
                        punctuation = punctuation or tokens[b - 2][-1] in PUNCTUATION
                    candidates.append((len(tail) + 1, 0 if b == len(tokens) or punctuation else 1, -b, b, tail))
            if not candidates:
                return None
            _, _, _, b, tail = min(candidates)
            return (''.join(tokens[a:b]),) + tail
        result = solve(0, 0)
        assert result is not None, (text, limit, scale, max_rows)
        assert ''.join(result) == text
        return result
    counts = Counter()
    proof = []
    for row in rows:
        key = (row['file'], row['column'])
        settings = None
        if key == ('script/21', 'title'):
            settings = (512 - 40 * 512 / 480 - 8, 0.85, 3, 'route_de/title+status/0x6fba0')
        elif key == ('script/21', 'summary'):
            settings = (808, 0.95, 5, 'route_ol/0x6fd20')
        elif key == ('script/41', 'message') or (row['file'] == 'script/10' and row['row'] in (128, 129, 130)):
            settings = (536 - 32 - 32, 0.78, 3, 'shopinfowin/0x5af80')
        old = row['translation']
        if settings and old:
            limit, scale, max_rows, consumer = settings
            flattened = old.replace('#n', '')
            parts = wrap(flattened, limit, scale, max_rows)
            row['translation'] = '#n'.join(parts)
            assert row['translation'].replace('#n', '') == old.replace('#n', '')
            measured = [sum((token_width(t, scale) for t in ATOM.findall(p))) for p in parts]
            assert max(measured) <= limit + 0.0001
            if row['format'] == 'fixed_ff_padded':
                assert len(encode(row['translation'])) + 1 <= row['capacity']
            counts['reviewed'] += 1
            counts['changed'] += old != row['translation']
            proof.append({'file': row['file'], 'row': row['row'], 'column': row['column'], 'consumer': consumer, 'limit': limit, 'scale': scale, 'rows': len(parts), 'widths': measured, 'before': old, 'after': row['translation']})
    (HERE / 'reports/table_layout_frozen.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    result = {'counts': dict(counts), 'checks': proof, 'title_vs_summary_correction': 'route_de consumes +2 TITLE and appends status. Only route_ol consumes +66 SUMMARY.', 'other_fields': 'Native markers retained; selectable input repertoire preserved; dynamic auto-sizing consumers and original scale controls retained.', 'runtime_tested': False}
    (HERE / 'reports/table_layout_proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(dict(counts))
if __name__ == '__main__':
    main()
