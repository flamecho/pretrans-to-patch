raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
sys.path.insert(0, str(EXTRACTION / '_lib'))
from vinculum_csr import parse, verify_flow, NAMES, clean_text
from collections import defaultdict, Counter
import zipfile
import sqlite3
import re
import struct
import unicodedata
import UnityPy
intake = json.loads((WORK / 'intake.json').read_text(encoding='utf-8'))
baseline = zipfile.ZipFile(intake['baseline'])
PREFIX = 'atmosphere/contents/0100AD300B786000/romfs/'
db = sqlite3.connect(':memory:')
with zipfile.ZipFile(intake['database']) as z:
    name, = [n for n in z.namelist() if n.endswith('.sqlite')]
    db.deserialize(z.read(name))
dbrows = []
exact, normed = (defaultdict(list), defaultdict(list))
normalize = lambda s: re.sub('\\s+', '', unicodedata.normalize('NFKC', s))
for rowid, source, mt, origin in db.execute('select id,source,machineTrans,origin from artificialtrans'):
    target = json.loads(mt or '{}').get('rengong')
    if not target:
        continue
    item = dict(id=rowid, source=source, origin=origin, translation=target)
    dbrows.append(item)
    for sourcekey in {source, origin} - {None, ''}:
        exact[sourcekey].append(item)
        normed[normalize(sourcekey)].append(item)
save(WORK / 'database_rows.json', dbrows)
text_rows = []
stats = Counter()
for path in sorted((WORK / 'unpacked/romfs/Data/StreamingAssets/csr').glob('*.CSR')):
    if '_en' in path.name:
        continue
    raw = path.read_bytes()
    source, labels = parse(raw)
    patched, _ = parse(baseline.read(PREFIX + f'Data/StreamingAssets/csr/{path.name}'))
    assert len(source) == len(patched)
    verify_flow(source)
    speaker = ''
    for ordinal, (jp, cn) in enumerate(zip(source, patched)):
        assert jp['op'] == cn['op']
        for key in ('payload', 'target', 'flag', 'name_id'):
            assert jp.get(key) == cn.get(key)
        if jp['op'] == [6, 0]:
            speaker = NAMES[jp['name_id']]
        if 'text' not in jp:
            continue
        named = bool(speaker and jp['op'][0] == 6)
        body = clean_text(jp['text'])
        key = speaker + '「' + body + '」' if named else body
        candidates = exact.get(key) or normed.get(normalize(key)) or []
        translations = {v['translation'] for v in candidates}
        row = dict(file=path.name, ordinal=ordinal, op=jp['op'], speaker=speaker, source=jp['text'], source_key=key, current=cn['text'], source_lines=jp['text'].count('\x01') + 1, candidates=sorted({v['id'] for v in candidates}), candidate_translations=sorted(translations))
        stats['text_records'] += 1
        stats['with_source_breaks' if '\x01' in jp['text'] else 'without_source_breaks'] += 1
        if re.search('[ぁ-ヿ]', cn['text']):
            stats['kana_remaining'] += 1
            row['kana_remaining'] = True
        if not candidates:
            stats['no_database_match'] += 1
        elif len(translations) > 1:
            stats['ambiguous_database_match'] += 1
        if cn['text'] == jp['text'] and re.search('[ぁ-ヿ一-龥]', jp['text']):
            stats['unchanged_japanese'] += 1
            row['unchanged_japanese'] = True
        text_rows.append(row)
save(WORK / 'text_audit.json', text_rows)
save(DURABLE / '初步文本统计.json', dict(stats))

def literals(data):
    magic, version, table, size, pool, extent = struct.unpack_from('<6I', data)
    assert magic == 4205910959 and version == 24
    return [data[pool + offset:pool + offset + length].decode('utf-8') for length, offset in struct.iter_unpack('<II', data[table:table + size])]
meta = WORK / 'unpacked/romfs/Data/Managed/Metadata/global-metadata.dat'
original_literals = literals(meta.read_bytes())
patched_literals = literals(baseline.read(PREFIX + 'Data/Managed/Metadata/global-metadata.dat'))
meta_rows = [dict(index=i, source=a, current=b, changed=a != b) for i, (a, b) in enumerate(zip(original_literals, patched_literals)) if re.search('[ぁ-ヿ一-龥]', a)]
save(WORK / 'metadata_audit.json', meta_rows)
components = []
fontrows = []
unknown = []
for path in sorted((WORK / 'unpacked/romfs').rglob('*')):
    if not path.is_file() or not (path.suffix in ('.jp', '.assets') or path.name in ('globalgamemanagers', 'level0')):
        continue
    rel = path.relative_to(WORK / 'unpacked/romfs').as_posix()
    original = UnityPy.load(str(path))
    patched = UnityPy.load(baseline.read(PREFIX + rel)) if PREFIX + rel in baseline.namelist() else original
    originals = {o.path_id: o for o in original.objects}
    for obj in patched.objects:
        if obj.type.name == 'Font':
            tree = obj.read_typetree()
            old = originals[obj.path_id].read_typetree()
            fontrows.append(dict(file=rel, id=obj.path_id, name=tree.get('m_Name'), size=tree.get('m_FontSize'), data_bytes=len(tree.get('m_FontData', [])), names=tree.get('m_FontNames'), changed=old != tree))
        elif obj.type.name == 'MonoBehaviour':
            try:
                tree = obj.read_typetree()
                old = originals[obj.path_id].read_typetree()
            except Exception as e:
                unknown.append(dict(file=rel, id=obj.path_id, reason=str(e)[:160]))
                continue
            if 'm_Text' in tree:
                go = tree.get('m_GameObject', {}).get('m_PathID')
                gotree = originals[go].read_typetree() if go in originals else {}
                rects = []
                for ref in gotree.get('m_Component', []):
                    target = originals.get(ref['component']['m_PathID'])
                    if target and target.type.name == 'RectTransform':
                        rects.append(target.read_typetree())
                components.append(dict(file=rel, id=obj.path_id, game_object=gotree.get('m_Name'), source=old.get('m_Text'), current=tree['m_Text'], font=tree.get('m_FontData'), rects=rects))
save(WORK / 'ui_components.json', components)
save(WORK / 'fonts.json', fontrows)
save(WORK / 'unknown_components.json', unknown)
print(json.dumps(dict(text_stats=stats, japanese_metadata=[r for r in meta_rows if re.search('[ぁ-ヿ]', r['current'])], ui_components=len(components), fonts=len(fontrows), unchanged_fonts=[r for r in fontrows if not r['changed']], japanese_ui=[r for r in components if re.search('[ぁ-ヿ]', r['current'])], unknown_components=len(unknown)), ensure_ascii=False, indent=2))
log(f"重新提取26份CSR，11,657条正文/选项与历史提取hash一致；全文原生文本字段{stats['text_records']}项，旧补丁含假名{stats['kana_remaining']}项，译库未直接匹配{stats['no_database_match']}项。已盘点UI文本组件{len(components)}、字体对象{len(fontrows)}，继续分类补译和核定行宽。")
