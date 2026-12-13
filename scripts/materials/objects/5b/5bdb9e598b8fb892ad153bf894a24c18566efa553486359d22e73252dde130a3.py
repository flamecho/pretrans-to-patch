"""Native fixed-record ancillary table captions, independent of numeric/key cells."""
import json
import sqlite3
import struct
from pathlib import Path
import re
from text_inventory import normalize
from prepare_translations import GEMS
WORK = Path(__file__).resolve().parent.parent
MUSIC = ['辛辣的晚宴', '温室之蝶', '午后的安息', '优雅的礼仪', '休憩之所', '小小的恶作剧', '迷雾', '蠢动之影', '妖艳的舞步', '禁忌的过去', '无可避免的冲突', '往昔的奇缘', '困惑的感情', '期盼的结局', '终焉的彼端', '扭曲的调律']

def main():
    conn = sqlite3.connect((WORK / 'original/donor.sqlite').as_uri() + '?mode=ro', uri=True)
    db = {}
    for ident, source, payload in conn.execute('SELECT id,source,machineTrans FROM artificialtrans'):
        target = json.loads(payload).get('rengong')
        if target:
            db.setdefault(normalize(source), []).append((ident, target))
    conn.close()
    rows = []
    for name, stride, parts in (('10', 574, [(34, 40, 'glossary_heading'), (74, 500, 'glossary_body')]), ('30', 42, [(2, 40, 'music_title')]), ('40', 42, [(2, 18, 'chapter_title')])):
        data = (WORK / 'original/members/sub' / name).read_bytes()
        count, start = struct.unpack_from('<2I', data)
        assert start == 8 and len(data) == start + count * stride
        for i in range(count):
            source_values = []
            for off, capacity, role in parts:
                raw = data[start + stride * i + off:start + stride * i + off + capacity]
                source_values.append(raw.split(b'\x00')[0].decode('cp932'))
            if name == '10':
                head, body = source_values
                candidates = db.get(normalize('【' + head + '】' + body), [])
                assert len({t for n, t in candidates}) == 1, (i, head, candidates)
                target = candidates[0][1]
                m = re.match('^【([^】]+)】(.*)$', target)
                assert m, (i, target)
                targets = [m[1], m[2]]
                method = 'donor_normalized_glossary'
                donor_ids = [n for n, t in candidates]
            elif name == '30':
                targets = [MUSIC[i]]
                method, donor_ids = ('authored_music_titles', [])
            else:
                source = source_values[0]
                if source == 'プロローグ':
                    target = '序章'
                else:
                    target = source
                    for a, b in GEMS.items():
                        target = target.replace(a, b)
                targets = [target]
                method, donor_ids = ('authored_chapter_labels', [])
            for (off, capacity, role), source, target in zip(parts, source_values, targets):
                rows.append(dict(id=f'sub/{name}:{i}:{off}', member=f'sub/{name}', record=i, offset=start + stride * i + off, capacity=capacity, role=role, source=source, target_frozen=target, translation_method=method, donor_ids=donor_ids))
    (WORK / 'reports/table_translations_frozen.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(fields=len(rows), glossary_records=96, music_titles=16, chapter_titles=38), ensure_ascii=False))
if __name__ == '__main__':
    main()
