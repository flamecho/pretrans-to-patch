"""Semantic native soft rows using proved glyph advances and frozen wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re
import sys
import jieba
HERE = Path(__file__).resolve().parent
BODY_LIMIT = 840
sys.path.insert(0, str(HERE / 'adapters'))
from bws_ffu_font import read_uf
CLOSERS = set('，。！？、；：」』）】》〉,.!?;:)]}”’')
OPENERS = set('「『（【《〈([{“‘')
PUNCTUATION = set('，。！？、；：,.!?;:')
ATOM = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|[A-Za-z0-9]+(?:[.·\\-][A-Za-z0-9]+)*|[—─…]+|[\\s\\S]')
jieba.setLogLevel(40)
for word in ('阿贝尔', '拉斯汀', '帕修', '尼凯', '蒂法雷特', '威廉', '尼尔瓦纳', '尤莉亚娜', '萨玛尔娜', '达格洛特', '梅菲斯特', '谢拉扎尔', '莱奥尼达斯', '吉潘古', '魔剑', '萨菲亚', '萨菲尔'):
    jieba.add_word(word, 100000)

def main():
    proof = json.loads((HERE / 'font_ready/proof.json').read_text('utf-8'))
    assert proof['status'] == 'BAKED_STATIC_PASS'
    font = read_uf((HERE / 'font_ready/msgfont.ffu').read_bytes())
    encoding = {c: bytes.fromhex(code) for c, code in proof['encoding'].items()}
    widths = {c: font.glyphs[font.mapping[int.from_bytes(code, 'big')]][0] * 0.5 for c, code in encoding.items()}

    def width(token):
        if token == '#Name[1]':
            return 5 * 32
        if token.startswith('#'):
            return 0
        return sum((widths[c] for c in token if c not in '\t\r\n'))

    @lru_cache(maxsize=100000)
    def wrap(text, source_owners):
        tokens = ATOM.findall(text)
        owners = dict(source_owners)
        prefix = [0]
        for t in tokens:
            prefix.append(prefix[-1] + width(t))
        word_ends = set()
        at = 0
        for word in jieba.cut(text, HMM=False):
            at += len(word)
            word_ends.add(at)
        positions = [0]
        for t in tokens:
            positions.append(positions[-1] + len(t))
        n = len(tokens)

        def valid(a, b, line):
            if prefix[b] - prefix[a] > BODY_LIMIT + 0.0001:
                return False
            if a and tokens[a][0] in CLOSERS or (b < n and tokens[b - 1][-1] in OPENERS):
                return False
            for k, owner in source_owners:
                if a <= k < b and line != owner:
                    return False
            return True

        @lru_cache(None)
        def solve(a, line):
            if a == n:
                return ()
            if line >= 3:
                return None
            options = []
            for b in range(a + 1, n + 1):
                if prefix[b] - prefix[a] > BODY_LIMIT + 0.0001:
                    break
                if not valid(a, b, line):
                    continue
                if b < n and positions[b] not in word_ends:
                    continue
                tail = solve(b, line + 1)
                if tail is None:
                    continue
                punctuation = tokens[b - 1][-1] in PUNCTUATION
                if tokens[b - 1][-1] in '」』）】' and b >= 2:
                    punctuation = punctuation or tokens[b - 2][-1] in PUNCTUATION
                options.append((len(tail) + 1, 0 if b == n or punctuation else 1, -b, b, tail))
            if not options:
                return None
            _, _, _, b, tail = min(options)
            return (''.join(tokens[a:b]),) + tail
        result = solve(0, 0)
        assert result is not None, (text, source_owners)
        assert ''.join(result) == text
        return result
    stats = Counter()
    samples = []
    maximum = 0
    output = HERE / 'reports/layout_frozen.jsonl'
    with output.open('w', encoding='utf-8') as stream:
        for line in (HERE / 'reports/wording_frozen.jsonl').open(encoding='utf-8'):
            row = json.loads(line)
            text = row['translation']
            role = row['role']
            records = row['records']
            if role in ('body', 'name_variant_body', 'debug_body'):
                source_owner = [i for i, r in enumerate(records) for t in ATOM.findall(r['source']) if t == '#Name[1]' or t == '\t']
                anchors = [k for k, t in enumerate(ATOM.findall(text)) if t == '#Name[1]' or t == '\t']
                assert len(source_owner) == len(anchors), row
                parts = list(wrap(text, tuple(zip(anchors, source_owner))))
                stats['visible_body_rows'] += len(parts)
                stats['semantically_wrapped_groups'] += len(parts) > 1
                if len(parts) > len(records):
                    stats['inserted_native_soft_rows'] += len(parts) - len(records)
                maximum = max(maximum, *(sum((width(t) for t in ATOM.findall(p))) for p in parts))
                if len(parts) == 3 and len(samples) < 30:
                    samples.append({'id': row['id'], 'parts': parts})
            else:
                assert len(records) == 1, row
                parts = [text]
            row['parts'] = parts + [''] * max(0, len(records) - len(parts))
            assert ''.join(row['parts']) == text
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
            stats[role] += 1
    report = {'counts': dict(stats), 'body_limit_ui': BODY_LIMIT, 'max_body_width_ui': maximum, 'body_max_rows': 3, 'content_width_evidence': 'Frame 0: 960 - left 64 - right 40 - text X offset 16 = 840. Native initializer 0x463d0 captured using bounded CPU; origin in 0x873a0 and frame border accounting in 0x86b40.', 'dynamic_name_measurement': 'Five fullwidth CP932 characters (native 11-byte field); default name remains dynamic', 'fifteen_character_rule': 'Review trigger only; native width and phrase boundaries determine breaks', 'samples': samples, 'runtime_tested': False}
    (HERE / 'reports/layout_plan_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(report['counts']), maximum)
if __name__ == '__main__':
    main()
