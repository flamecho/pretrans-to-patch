"""Restore rich spans against reviewed Chinese text, with explicit semantic mapping."""
import _ptp_source_config_62ffe8f04c as _ptp_config
from pathlib import Path
import collections
import json
import re
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
RUBY = re.compile('<ruby=([^>]+)>(.*?)</ruby>', re.S)
TAG = re.compile('<[^<>]+>')
SOFT = re.compile('\\\\r\\\\n|\\\\n|\\r\\n|\\n')
SPAN_ROWS = _ptp_config.value('text_data_72a8c717aa')
SPANS = dict(((a, (b, c)) for a, b, c in (line.split('|') for line in SPAN_ROWS.strip().splitlines())))
MERGES = {'DayBreak': (('Ｄａｙ', 'Ｂｒｅａｋ'), '破晓'), 'light up to you': (('ｌｉｇｈｔ', 'ｕｐ', 'ｔｏ', 'ｙｏｕ'), '为你点亮'), 'get a light': (('ｇｅｔ', 'ａ', 'ｌｉｇｈｔ'), '点亮光芒'), '魅影': (('ＴＨＥ', 'ＰＨＡＮＴＯＭ'), 'The Phantom')}
ALIGN_EXCEPTIONS = {(2961, 0, 394), (2961, 0, 395), (2961, 0, 432)}

def replace_span(text, span, reading):
    assert text.count(span) == 1, (span, text)
    return text.replace(span, f'<ruby={reading}>{span}</ruby>', 1)

def main():
    ledger = [json.loads(line) for line in (ROOT / 'story_ledger.jsonl').read_text(encoding='utf8').splitlines()]
    overrides = []
    stats = collections.Counter()
    glyphs = set()
    for r in ledger:
        src = r['source']
        key = (r['pid'], r['sheet'], r['row'])
        if '<ruby=' not in src and '<size=' not in src and (key not in ALIGN_EXCEPTIONS):
            continue
        target = r['target_flat']
        baseline = target
        notes = []
        if (r['pid'], r['row']) == (3173, 292):
            assert 'grieffullaby' in target
            target = target.replace('grieffullaby', 'grieflullaby')
            notes.append('人工译库 grieffullaby 误拼；按源文全角 ｇｒｉｅｆｌｕｌｌａｂｙ 精确恢复 grieflullaby。')
        source_pairs = RUBY.findall(src)
        bases = [base for _, base in source_pairs]
        merged_bases = set()
        for span, (group, reading) in MERGES.items():
            if all((base in bases for base in group)):
                assert span in target
                target = replace_span(target, span, reading)
                merged_bases.update(group)
                notes.append('源文逐词注音合并到完整术语 ' + span + '；避免切开译文中的单一词义。')
                stats['semantic_merge_rows'] += 1
        used = []
        for reading, base in source_pairs:
            if base in merged_bases:
                continue
            span, annotation = SPANS[base]
            target = replace_span(target, span, annotation)
            used.append(dict(source_reading=reading, source_span=base, target_span=span, target_reading=annotation))
        if source_pairs:
            stats['ruby_rows'] += 1
            stats['ruby_source_groups'] += len(source_pairs)
            stats['ruby_target_groups'] += len(RUBY.findall(target))
            notes.append('注音逐项映射到人工译文的实际人名或术语；人名用中文拼音，舞台术语与英文专名用中文释义，强调点按目标字数保留。')
        sizes = re.findall('<size=([^>]+)>', src)
        if sizes:
            assert len(sizes) == 1 and src.startswith('<size=') and re.search('</size>$', src)
            target = '<size=' + sizes[0] + '>' + target + '</size>'
            notes.append('保留源文 size=' + sizes[0] + ' 的整句强调字号和作用范围。')
            stats['size_rows'] += 1
        align_handled = key in ALIGN_EXCEPTIONS
        if align_handled:
            if key[2] in (394, 395):
                assert src.endswith('</align>') and '<align=' not in src
                target += '</align>'
                notes.append('源行仅含句尾 </align>，按原值保留跨行左对齐关闭，不凭空增加开标签。')
            else:
                assert src.count('<align="left">') == 2 and src.endswith('</align>')
                boundary = '滴在了'
                assert target.count(boundary) == 1
                target = '<align="left">' + target.replace(boundary, '<align="left">' + boundary, 1) + '</align>'
                notes.append('源文在落向地下后重复打开 left；按译文对应“滴在了……”短语边界保留第二开标签及句尾关闭。')
            stats['align_exception_rows'] += 1
        else:
            assert '<align=' not in target
        flat = re.sub('<(?!param=)[^<>]+>', '', target)
        expected = baseline.replace('grieffullaby', 'grieflullaby') if (r['pid'], r['row']) == (3173, 292) else baseline
        assert flat == expected, (r['pid'], r['row'], flat, expected)
        assert collections.Counter(re.findall('<param=[^>]+>', src)) == collections.Counter(re.findall('<param=[^>]+>', target))
        assert not SOFT.search(target)
        assert not re.search('[\\u3040-\\u30ff]', ''.join((reading for reading, _ in RUBY.findall(target))))
        glyphs.update(TAG.sub('', target))
        glyphs.update(''.join((reading for reading, _ in RUBY.findall(target))))
        overrides.append(dict(pid=r['pid'], sheet=r['sheet'], row=r['row'], source=src, target=target, baseline=baseline, note=' '.join(notes), source_ruby=source_pairs, target_ruby=RUBY.findall(target), mapped_spans=used, source_sizes=sizes, source_align=re.findall('</?align[^>]*>', src), align_handled=align_handled, visible_text_correction=flat != baseline))
    assert len(overrides) == 92, len(overrides)
    (OUT / 'overrides.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in overrides)), encoding='utf8')
    (OUT / 'glyphs.txt').write_text(''.join(sorted(glyphs)), encoding='utf8')
    stats['overrides'] = len(overrides)
    (OUT / 'evidence.json').write_text(json.dumps(dict(counts=stats, all_align_whole_message=False, align_owner='parent except three explicit align_handled overrides', align_inventory=dict(any_align_rows=344, opening_rows=342, closing_only_rows=2, repeated_interior_opening_rows=1), source='story_ledger.jsonl reviewed target_flat', checks=['visible text unchanged except reviewed grieflullaby correction', 'dynamic param token counts unchanged', 'source size values unchanged', 'no inserted soft breaks', 'no displayed Japanese reading left', 'each source/target span checked in full row']), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(stats, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
