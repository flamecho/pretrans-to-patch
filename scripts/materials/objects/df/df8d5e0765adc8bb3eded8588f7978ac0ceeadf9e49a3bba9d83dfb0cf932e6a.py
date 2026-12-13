from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import collections
import json
import re
import sqlite3
import unicodedata
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_5765687251'))
DBZIP = Path(_ptp_config.value('input_364b478dab'))
JAPANESE = re.compile('[\\u3040-\\u30ff]')

def norm(s: str) -> str:
    s = unicodedata.normalize('NFKC', s)
    return re.sub('\\s+', '', s)

def machine_translation(raw: str) -> str:
    try:
        return json.loads(raw or '{}').get('rengong', '')
    except (json.JSONDecodeError, AttributeError):
        return ''
with zipfile.ZipFile(DBZIP) as z:
    db = sqlite3.connect(':memory:')
    db.deserialize(z.read('Sullyland Nursery Rhyme.sqlite'))
    db_rows = db.execute('SELECT id, source, machineTrans FROM artificialtrans WHERE source IS NOT NULL').fetchall()
index = collections.defaultdict(list)
for rid, source, raw_translation in db_rows:
    translation = machine_translation(raw_translation)
    if translation:
        index[norm(source)].append((rid, source, translation))
ui_rows = json.loads((WORK / 'active_ui_japanese.json').read_text(encoding='utf-8'))
output = []
for row in ui_rows:
    hits = index.get(norm(row['text']), [])
    output.append({**row, 'match_count': len(hits), 'matches': [{'db_id': rid, 'source': source, 'translation': translation} for rid, source, translation in hits[:10]]})
(WORK / 'active_ui_db_matches.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
print('UI rows:', len(output), 'matched:', sum((bool(r['match_count']) for r in output)), 'unmatched:', sum((not r['match_count'] for r in output)))
base = WORK / 'unpacked' / 'base_system' / 'DATABASE'
patched = WORK / 'unpacked' / 'patched_system' / 'DATABASE'
gbin_results = []
for path in sorted(patched.glob('*.gbin')):
    source = base / path.name
    if not source.exists() or source.read_bytes() == path.read_bytes():
        continue
    data = path.read_bytes()
    strings = []
    for raw in data.split(b'\x00'):
        if not raw:
            continue
        try:
            value = raw.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if JAPANESE.search(value):
            strings.append(value)
    if strings:
        gbin_results.append({'file': path.name, 'japanese_strings': strings})
(WORK / 'changed_gbin_japanese.json').write_text(json.dumps(gbin_results, ensure_ascii=True, indent=2), encoding='utf-8')
base_root = WORK / 'unpacked' / 'base_system'
patched_root = WORK / 'unpacked' / 'patched_system'
changed = []
for p in sorted(patched_root.rglob('*')):
    if p.is_file():
        rel = p.relative_to(patched_root)
        q = base_root / rel
        if not q.exists() or q.read_bytes() != p.read_bytes():
            changed.append(rel.as_posix())
(WORK / 'changed_system_members.json').write_text(json.dumps(changed, ensure_ascii=True, indent=2), encoding='utf-8')
print('changed system members:', len(changed), 'GBIN files with Japanese:', len(gbin_results))
lang_summary = []
for path in sorted(patched.glob('*.gbin')):
    source = base / path.name
    if not source.exists() or source.read_bytes() == path.read_bytes():
        continue
    data = path.read_bytes()
    jp_values = []
    zh_only_values = []
    for raw in data.split(b'\x00'):
        if not raw:
            continue
        try:
            value = raw.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if JAPANESE.search(value):
            jp_values.append(value)
        elif re.search('[\\u3400-\\u9fff]', value):
            zh_only_values.append(value)
    lang_summary.append({'file': path.name, 'japanese_count': len(jp_values), 'chinese_without_kana_count': len(zh_only_values), 'chinese_without_kana_values': zh_only_values})
(WORK / 'changed_gbin_language_summary.json').write_text(json.dumps(lang_summary, ensure_ascii=True, indent=2), encoding='utf-8')
