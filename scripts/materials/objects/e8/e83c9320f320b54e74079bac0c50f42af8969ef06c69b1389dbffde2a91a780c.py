"""Pre-approval text/coverage intake. Historical regex extraction is triage only."""
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import csv
import hashlib
import importlib.util
import io
import json
import sqlite3
import sys
import zipfile
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
FONT = ROOT / 'resources/fonts/Akuyaku-SourceHanSans-2.005R-20261205'
REPORT = ROOT / '解析报告/悪役令嬢_NS_补译字体排版_20261205'

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    spec = importlib.util.spec_from_file_location('historical_akuyaku', ROOT / 'tools/build_akuyaku_patch.py')
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    base = WORK / 'romfs/Data/StreamingAssets'
    names = {int(r['ID']): r['Jp'] for r in csv.DictReader(io.StringIO((base / 'localize_name.csv').read_text(encoding='utf-8-sig')))}
    db = sqlite3.connect(f"file:{(WORK / 'translation.sqlite').as_posix()}?mode=ro", uri=True)
    exact = defaultdict(set)
    normalized = defaultdict(set)
    all_targets = []
    for source, raw in db.execute('select source,machineTrans from artificialtrans'):
        target = json.loads(raw or '{}').get('rengong')
        if not target:
            continue
        exact[source].add(target)
        normalized[old.normalize_source(source)].add(target)
        all_targets.append(target)
    rows = []
    counts = Counter()
    for path in sorted((base / 'csr').glob('*.CSR')):
        data = path.read_bytes()
        for rec in old.collect_csr_texts(data, set(names)):
            source = rec['source']
            match = exact.get(source, set())
            mode = 'exact'
            if not match:
                match = normalized.get(old.normalize_source(source), set())
                mode = 'normalized_candidate'
            if len(match) != 1:
                mode = 'missing' if not match else 'ambiguous'
            counts[mode] += 1
            rows.append({'file': path.name, 'offset': rec['position'], 'payload_start': rec['start'], 'source': source, 'opcode_hex': rec['opcode'].hex(), 'name_id_heuristic': rec['name_id'], 'match_mode': mode, 'target_candidates': sorted(match), 'warning': 'Historical byte-pattern scan and 60-byte name lookback; native command parser required before rewriting.'})
    with (WORK / 'preliminary_text_candidates.jsonl').open('w', encoding='utf-8', newline='\n') as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + '\n')
    with (WORK / 'preliminary_japanese.txt').open('w', encoding='utf-8', newline='\n') as out:
        for row in rows:
            out.write(row['source'] + '\n')
    required = sorted({c for text in all_targets + list(old.NAME_TRANSLATIONS.values()) + list(old.PREFAB_TEXT.values()) for c in text if not c.isspace() and ord(c) >= 32})
    coverage = {}
    for weight in ('Light', 'Regular', 'Medium', 'Bold', 'Heavy'):
        path = FONT / f'SourceHanSansSC-{weight}.otf'
        cmap = TTFont(path).getBestCmap()
        missing = [c for c in required if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
        coverage[weight] = {'font_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'required_character_count': len(required), 'missing': missing, 'scope': 'All supplied donor targets plus historical names/UI candidates; recompute after final supplementation.'}
    intake = {'status': 'FONT_PREVIEW_PENDING_USER_APPROVAL', 'provisional_text_candidates': len(rows), 'match_candidates': dict(counts), 'candidate_coverage': coverage, 'required_characters': ''.join(required), 'runtime_tested': False, 'final_translation_completeness_claimed': False, 'known_parser_gap': 'CSR opcode(2,8) differs from sibling layouts; existing regex reader is discovery only. Confirm actual native handlers before any text rewrite.', 'native_analysis': 'Matching NSO/metadata successfully analyzed with isolated Il2CppDumper; metadata27/native27.1.', 'approval_gate': 'No full font replacement, script rewrite, new release or cleanup before requested preview decision.'}
    dump(WORK / 'preapproval_intake.json', intake)
    REPORT.mkdir(exist_ok=True)
    record = json.loads((WORK / 'font_previews/预览记录.json').read_text(encoding='utf-8'))
    for source in (WORK / 'source_identity.json', WORK / 'font_sources.json', WORK / 'font_inventory.json', WORK / 'translation_intake.json', WORK / 'preapproval_intake.json', WORK / 'font_previews/预览记录.json', WORK / 'font_previews/四字重_对应总览.png', WORK / 'font_previews/正文M_Regular与Medium_十字对比.png'):
        dest = REPORT / source.name
        dest.write_bytes(source.read_bytes())
        assert dest.read_bytes() == source.read_bytes()
    (REPORT / '阶段报告.md').write_text(f"{_ptp_config.value('text_data_05e980fd32')}{FONT}{_ptp_config.value('text_data_9837776c5a')}{len(rows):,}项仅为初步候选，匹配结果{dict(counts)}{_ptp_config.value('text_data_8426ff4254')}{len(required):,}{_ptp_config.value('text_data_7cea9d03e7')}{WORK}`。所有资料继续保留至最终验收，现有旧补丁SHA和原输入散列见source_identity.json。\n", encoding='utf-8', newline='\n')
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f"\n- {stamp}{_ptp_config.value('text_data_9489ba0353')}{len(required)}字预检缺字0。初步{len(rows)}{_ptp_config.value('text_data_c1469ac30f')}"
    for path in (WORK / 'progress.md', Path(_ptp_config.value('input_b8ab352c05'))):
        with path.open('a', encoding='utf-8', newline='\n') as out:
            out.write(line)
    print(json.dumps({'report': str(REPORT / '阶段报告.md'), 'text_candidates': len(rows), 'matches': dict(counts), 'candidate_characters': len(required), 'coverage': {k: len(v['missing']) for k, v in coverage.items()}, 'font_approval_pending': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
