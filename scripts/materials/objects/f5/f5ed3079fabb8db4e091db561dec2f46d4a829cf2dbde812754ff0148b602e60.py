"""Current-title isolated adapters; historical builders are never invoked."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
from bisect import bisect_right
from datetime import datetime, timezone, timedelta
import ast
import hashlib
import importlib.util
import json
import math
import re
import sqlite3
import struct
import sys
import types
import unicodedata
from rapidfuzz import fuzz, process
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
TOOLS = ROOT / 'tools'
SKILL = Path(_ptp_config.value('input_c880290ddf'))
REPORT = ROOT / '解析报告/忍び恋うつつ_NS_补译字体排版_20261205'
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(SKILL / 'scripts/_lib'))
sys.path.insert(0, str(SKILL / 'scripts'))

def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def definitions(path, namespace, assignment_filter=None):
    tree = ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) or (isinstance(node, ast.Assign) and assignment_filter and assignment_filter(node))]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
typed = types.SimpleNamespace()
typed_env = dict(struct=struct, bisect_right=bisect_right, bisect_left=__import__('bisect').bisect_left, Counter=Counter)
definitions(TOOLS / 'ghp_stcm_rewrite.py', typed_env)
definitions(TOOLS / 'stcm_typed_rewrite.py', typed_env)
typed.__dict__.update(typed_env)
extractor = load_file('shinobi_current_stcm_scanner', SKILL / 'scripts/stcm2l_extract.py')
roles = load_file('shinobi_current_extraction_roles', SKILL / 'scripts/_lib/shinobi_ns_extract.py')
L = load_file('shinobi_current_legacy_lexicon', TOOLS / 'shinobi_ns_localization.py')
gstl = load_file('shinobi_current_gstl', TOOLS / 'gstl_native.py')
gbnl = load_file('shinobi_current_gbnl', TOOLS / 'bws_gbnl.py')
legacy = types.SimpleNamespace()
environment = dict(re=re, struct=struct, sqlite3=sqlite3, json=json, unicodedata=unicodedata, hashlib=hashlib, math=math, Path=Path, Counter=Counter, defaultdict=defaultdict, bisect_right=bisect_right, fuzz=fuzz, process=process, L=L, stcm2l=extractor, skill_shinobi_extract=roles, stcm_typed_rewrite=typed)
excluded = {'ROOT', 'WORK', 'RELEASE_DIR', 'TITLE_ID', 'BUILD_ID', 'VERSION', 'PATCH_STEM', 'PATCHED_SCRIPTS_DIR', 'EXEFS_PATCH_NAME', 'PREFIX', 'BYTECODE_SKILL', 'STCM2L_EXTRACTOR', 'PYTHON_PACKAGES', 'TOOLS'}
definitions(TOOLS / 'build_shinobi_ns_patch.py', environment, lambda node: all((isinstance(t, ast.Name) and t.id.isupper() and (t.id not in excluded) for t in node.targets)))
legacy.__dict__.update(environment)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def dump(name, value, root=WORK):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return path

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}《忍び、恋うつつ NS》{message}\n'
    for path in (WORK / 'progress.md', Path(_ptp_config.value('input_caa6b2bd7b'))):
        with path.open('a', encoding='utf-8') as handle:
            handle.write(line)
    print(message, flush=True)

def exports(raw):
    start, count = struct.unpack_from('<2I', raw, 32)
    return [{'name': raw[start + i * 40 + 4:start + i * 40 + 36].split(b'\x00')[0].decode('utf-8'), 'address': struct.unpack_from('<I', raw, start + i * 40 + 36)[0]} for i in range(count)]

def record_approval():
    raw = (WORK / 'font_previews/proposal_v2/preview_manifest.json').read_bytes()
    value = {'status': 'approved', 'user_message': '可以', 'date': '2026-12-05', 'preview_manifest_sha256': sha(raw), 'preview': str(WORK / 'font_previews/proposal_v2'), 'approved_fonts': json.loads(raw)['fonts'], 'cleanup_authorized': False, 'runtime_tested': False}
    path = WORK / 'font_approval.json'
    if path.exists():
        assert json.loads(path.read_text(encoding='utf-8')) == value
    else:
        dump('font_approval.json', value)
        dump('font_approval.json', value, REPORT)
        progress(_ptp_config.value('text_data_34112da981'))
if __name__ == '__main__':
    record_approval()
    print(json.dumps({'adapter': 'definition-only', 'current_extractor': str(SKILL), 'historical_build_called': False}, ensure_ascii=False))
