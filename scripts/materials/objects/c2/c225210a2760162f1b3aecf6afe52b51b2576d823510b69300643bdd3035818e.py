"""Build and statically verify a Vinculum Hearts JP LayeredFS localization."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
import unicodedata
import zipfile
import UnityPy
from fontTools import subset
from fontTools.ttLib import TTFont
SKILL = Path.home() / _ptp_config.value('input_92e77da2ab')
sys.path.insert(0, str(SKILL))
from vinculum_csr import NAMES, clean_text, parse, verify_flow

def norm(s):
    s = unicodedata.normalize('NFKC', s)
    return strip_space(s)

def strip_space(s):
    return re.sub('\\s+', '', s)

def translations(db_zip):
    db = sqlite3.connect(':memory:')
    try:
        with zipfile.ZipFile(db_zip) as z:
            name, = [name for name in z.namelist() if name.endswith('.sqlite')]
            db.deserialize(z.read(name))
        exact, space, loose = (defaultdict(set), defaultdict(set), defaultdict(set))
        for source, mt, origin in db.execute('select source,machineTrans,origin from artificialtrans'):
            if not mt:
                continue
            tr = json.loads(mt).get('rengong')
            if not isinstance(tr, str) or not tr.strip():
                continue
            for key in {source, origin} - {None, ''}:
                exact[key].add(tr)
                space[strip_space(key)].add(tr)
                loose[norm(key)].add(tr)
        return (exact, space, loose)
    finally:
        db.close()

def patch_csr(data, tables, counts, missing, filename):
    records, labels = parse(data)
    header_size = struct.unpack_from('<I', data, 8)[0]
    header = bytearray(data[:header_size])
    body = bytearray()
    offsets = {}
    expected = {}
    speaker = ''
    for rec in records:
        offsets[rec['relative']] = len(body)
        op = tuple(rec['op'])
        old = data[rec['offset']:rec['end']]
        if op == (6, 0):
            speaker = NAMES[rec['name_id']]
        if op in {(6, 1), (6, 3), (4, 17)}:
            jp = clean_text(rec['text'])
            named = bool(speaker and op[0] == 6)
            left, right = ('（', '）') if op == (6, 3) else ('「', '」')
            key = speaker + left + jp + right if named else jp
            values = tables[0].get(key) or tables[1].get(strip_space(key)) or tables[2].get(norm(key))
            counts['eligible'] += 1
            tr = None
            if values and len(values) == 1:
                tr = next(iter(values))
                if named:
                    match = re.fullmatch('[^「（\\r\\n]+[「（](.*)[」）]', tr, re.S)
                    tr = match[1] if match else None
                if not tr or any((ord(ch) < 32 for ch in tr)):
                    tr = None
            if tr is None:
                counts['unmatched'] += 1
                missing.append({'file': filename, 'offset': rec['offset'], 'source': key})
            else:
                counts['matched'] += 1
                if tr != rec['text']:
                    counts['changed'] += 1
                prefix = old[:3] if op == (4, 17) else old[:2]
                old = prefix + tr.encode('utf-8') + b'\x00' + (old[-4:] if op == (4, 17) else b'')
                expected[len(offsets) - 1] = tr
        body.extend(old)
    for idx in range(12, header_size, 8):
        label = struct.unpack_from('<I', header, idx)[0]
        struct.pack_into('<I', header, idx + 4, offsets[labels[label]])
    out = bytes(header + body)
    new, new_labels = parse(out)
    verify_flow(new)
    assert new_labels == {label: offsets[off] for label, off in labels.items()}
    assert len(new) == len(records)
    for idx, (a, b) in enumerate(zip(records, new)):
        for field in ('op', 'payload', 'target', 'flag', 'name_id'):
            assert a.get(field) == b.get(field), (filename, idx, field)
        assert b.get('text') == expected.get(idx, a.get('text')), (filename, idx, 'text')
    return (out, {ord(ch) for rec in new for ch in rec.get('text', '') if ord(ch) >= 32})

def font_bundle(path, font_path, chars):
    env = UnityPy.load(str(path))
    bundle, = env.files.values()
    fonts = [obj for obj in env.objects if obj.type.name == 'Font' and 'Rodin' in obj.read().m_Name]
    if not fonts:
        return (None, 0, set())
    all_chars = set(chars)
    for obj in fonts:
        with TTFont(io.BytesIO(bytes(obj.read().m_FontData))) as f:
            all_chars.update(f.getBestCmap())
    with TTFont(font_path) as font:
        cmap = font.getBestCmap()
        missing = chars - set(cmap)
        opt = subset.Options()
        opt.name_IDs = ['*']
        opt.legacy_kern = True
        sub = subset.Subsetter(options=opt)
        sub.populate(unicodes=all_chars)
        sub.subset(font)
        buffer = io.BytesIO()
        font.save(buffer)
    fontdata = buffer.getvalue()
    for obj in fonts:
        f = obj.read()
        f.m_FontData = list(fontdata)
        f.m_FontNames = ['LXGW WenKai']
        f.save()
    out = bundle.save(packer='original')
    rebuilt = {obj.path_id: obj for obj in UnityPy.load(out).objects if obj.type.name == 'Font'}
    assert all((bytes(rebuilt[obj.path_id].read().m_FontData) == fontdata for obj in fonts))
    return (out, len(fonts), missing)

def build(root, db, font, out):
    tables = translations(db)
    counts = Counter()
    missing = []
    chars = set(map(ord, ''.join(NAMES.values())))
    payload = {}
    for f in sorted((root / 'Data/StreamingAssets/csr').glob('*.CSR')):
        if '_en' in f.name:
            continue
        data, seen = patch_csr(f.read_bytes(), tables, counts, missing, f.name)
        chars.update(seen)
        payload[f.relative_to(root).as_posix()] = data
    assert len(payload) == 26 and counts['eligible'] == 11657
    missing_glyphs = set()
    for f in sorted((root / 'Data/StreamingAssets/prefab').glob('*.jp')):
        data, n, gaps = font_bundle(f, font, chars)
        if n:
            payload[f.relative_to(root).as_posix()] = data
            counts['font_objects'] += n
            missing_glyphs.update(gaps)
    if not counts['font_objects']:
        raise ValueError('No JP dynamic fonts found')
    needed = {ord(ch) for values in tables[0].values() for s in values for ch in s if '㐀' <= ch <= '鿿'}
    if missing_glyphs & needed:
        raise ValueError(f'Chinese glyphs missing: {sorted(missing_glyphs & needed)}')
    prefix = 'atmosphere/contents/0100AD300B786000/romfs/'
    report = {'title_id': '0100AD300B786000', 'update_cnmt_version': 262144, 'counts': dict(counts), 'missing_glyph_codepoints': sorted(missing_glyphs), 'unmatched': missing, 'runtime_tested': False}
    readme = f"{_ptp_config.value('text_data_7d93ec0b30')}{counts['matched']}/{counts['eligible']}，未匹配保留原文。\n原生名札、姓名输入、系统菜单和图像文字未汉化。字库使用霞鹜文楷，尚未实机测试。\n"
    sums = ''.join((f'{hashlib.sha256(data).hexdigest()}  {prefix}{name}\n' for name, data in sorted(payload.items())))
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(payload.items()):
            z.writestr(prefix + name, data)
        z.writestr('安装说明.txt', readme)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('SHA256SUMS.txt', sums)
        z.write(font.with_name('OFL.txt'), 'OFL.txt')
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for name, data in payload.items():
            assert z.read(prefix + name) == data
    print(json.dumps({**counts, 'missing_glyphs': len(missing_glyphs), 'output': str(out)}, ensure_ascii=False))
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'db', 'font', 'out'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    build(a.root, a.db, a.font, a.out)
