"""Snapshot only the historical structural helpers needed by this new build."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
import ast
import hashlib
import json
from pathlib import Path
WORK = Path(__file__).resolve().parent
TOOLS = Path(_ptp_config.value('input_684216eb0e'))
SKILL = Path(_ptp_config.value('input_c129ff0d7f'))
OUT = WORK / 'adapters'
OUT.mkdir(exist_ok=True)
records = []

def keep(source, name=None, transform=None):
    raw = source.read_bytes()
    text = raw.decode('utf-8-sig')
    if transform:
        text = transform(text)
    path = OUT / (name or source.name)
    assert not path.exists(), path
    path.write_text(text, encoding='utf-8')
    records.append({'source': str(source), 'source_sha256': hashlib.sha256(raw).hexdigest(), 'snapshot': str(path), 'snapshot_sha256': hashlib.sha256(path.read_bytes()).hexdigest()})

def functions(text, names, prelude):
    tree = ast.parse(text)
    found = {node.name: ast.get_source_segment(text, node) for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert set(names) <= set(found)
    return prelude + '\n\n' + '\n\n'.join((found[name] for name in names)) + '\n'
keep(TOOLS / 'ghp_stcm_rewrite.py', 'stcm_layout.py', lambda t: functions(t, ['u', 'put', 'layout'], '"""Historical typed layout, gated against the exact Senjou source before use."""\nimport struct'))
keep(TOOLS / 'prepare_bws_translation.py', 'translation_donor.py', lambda t: functions(t, ['norm', 'translation_table'], '"""Read-only donor matching; normalized hits remain contextual candidates."""\nfrom collections import defaultdict\nfrom pathlib import Path\nimport json,re,sqlite3,struct,unicodedata,zipfile,zlib'))
keep(SKILL / 'enbu_extract.py')
keep(SKILL / 'cpk.py')
keep(TOOLS / 'bws_ffu_font.py')
keep(TOOLS / 'senjou_names.py')
keep(TOOLS / 'senjou_static.py')

def adapt_audit(text):
    text = text.replace('from build_bws_patch import CPK', 'from cpk import CPK')
    text = text.replace('from prepare_bws_translation import translation_table,norm', 'from translation_donor import translation_table,norm')
    old = "archive=CPK(str(work/'resources/CONTENTS/GAME.cpk'))"
    new = "class Cache:\n        entries = json.loads((work/'reports/game_cpk_inventory.json').read_text('utf-8'))\n        def raw(self, entry):\n            return (work/'original_members/GAME'/entry['name']).read_bytes()\n        class NoClose:\n            def close(self): pass\n        f = NoClose()\n    archive=Cache()"
    assert old in text
    return text.replace(old, new)
keep(TOOLS / 'audit_senjou.py', transform=adapt_audit)
(OUT / 'adapter_provenance.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('Historical helpers snapshotted', len(records))
