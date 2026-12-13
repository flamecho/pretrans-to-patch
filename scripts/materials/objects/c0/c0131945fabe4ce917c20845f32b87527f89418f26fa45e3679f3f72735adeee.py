"""Write the report, capture final checks, and bind all deliverables by hash."""
import _ptp_source_config_e4007157ff as _ptp_config
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
W = Path(__file__).resolve().parent
BASE = W.parent
E = BASE / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
REPORT = BASE / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取报告.md'
TXT = BASE / '提取结果' / '[JP]ジャンのためなら世界を壊す.txt'
SKILL = Path(_ptp_config.value('input_4c76940a8c'))

def load(name):
    return json.loads((E / name).read_text(encoding='utf-8-sig'))

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')

def main():
    metrics = load('metrics.json')
    check = load('reading_source_validation.json')
    intake = load('checkpoint.json')
    assert check['status'] == 'PASS' and check['txt_sha256'] == digest(TXT) == metrics['output_sha256']
    quality = E / 'quality_checks'
    quality.mkdir(exist_ok=True)
    rows = load('reading_map.json')['rows']
    records = {x['id']: x for x in load('native_records.json')['records']}
    quote_rows = [row for row in rows if row['text'].count('「') != row['text'].count('」')]
    assert [x['line'] for x in quote_rows] == [555, 2306, 2885]
    warning_review = {'text_sha256': digest(TXT), 'quote_imbalance': [{'line': x['line'], 'record': records[x['record_ids'][0]], 'reason': 'original source lacks closing quote; preserved'} for x in quote_rows], 'latin_rows': [x for x in rows if re.search('[A-Za-z]', x['text'])], 'merge_candidate': {'lines': [3389, 3390, 3391], 'rows': rows[3388:3391], 'reason': 'three distinct @@message commands: 3, 6 and 9 ellipses; each is a separate click, not a derived merged page'}, 'sqrt': {'line': 3945, 'reason': 'literal source text in Ivan ending', 'row': rows[3944]}, 'allow_suppression_used': False, 'text_modified_to_silence_warnings': False}
    write_json(quality / 'warning_source_review.json', warning_review)
    report = _ptp_config.value('input_0f510a5320')
    REPORT.write_text(report, encoding='utf-8', newline='\n')
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    commands = []

    def run(argv, name):
        process = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', env=env)
        (quality / name).write_text(process.stdout + process.stderr, encoding='utf-8', newline='\n')
        commands.append({'argv': list(map(str, argv)), 'returncode': process.returncode, 'log': name, 'txt_sha256': digest(TXT), 'report_sha256': digest(REPORT)})
        assert process.returncode == 0, process.stdout + process.stderr
        print(name, 'PASS', flush=True)
    extraction = SKILL / 'scripts' / 'extraction'
    py = [sys.executable, '-B', '-X', 'utf8']
    run([*py, str(extraction / 'extraction_records.py'), str(E / 'native_records.json'), '--source-root', str(E / '源字段')], 'records_validation.log')
    run([*py, str(extraction / 'check_text.py'), '--report', str(REPORT), str(TXT)], 'check_text.log')
    run([*py, str(extraction / 'wrapup.py'), '--report', str(REPORT), '--text', str(TXT), '--single', '--checked-sha256', digest(TXT)], 'wrapup.log')
    run([*py, '-m', 'unittest', 'discover', '-s', str(extraction), '-p', 'test_air_abc.py'], 'skill_abc_tests.log')
    validation_env_path = Path(_ptp_config.value('input_597ee75625'))
    env['PYTHONPATH'] = str(validation_env_path)
    validator = Path(_ptp_config.value('input_1c0c2993e0'))
    run([*py, str(validator), str(SKILL)], 'skill_validation.log')
    scripts_dir = E / 'scripts'
    scripts_dir.mkdir(exist_ok=True)
    for file in W.glob('*.py'):
        shutil.copyfile(file, scripts_dir / file.name)
    for name in ('air_abc.py', 'air_body2.py', 'test_air_abc.py'):
        shutil.copyfile(extraction / name, scripts_dir / name)
    write_json(quality / 'commands_and_tools.json', {'python': sys.version, 'commands': commands, 'tool_hashes': [{'path': str(extraction / name), 'sha256': digest(extraction / name)} for name in ('air_abc.py', 'air_body2.py', 'test_air_abc.py', 'extraction_records.py', 'check_text.py', 'wrapup.py')]})
    intake.update(status='success; static extraction validated; awaiting acceptance', output_report=str(REPORT), output_text=str(TXT), output_lines=4048, output_sha256=digest(TXT), native_records=7997, runtime_executed=False, cleanup_performed=False, narrative_media_excluded=True)
    write_json(E / 'checkpoint.json', intake)
    final_paths = [REPORT, TXT, BASE / '解析报告' / 'allow' / '[JP]ジャンのためなら世界を壊す.charset']
    final_paths.extend((p for p in E.rglob('*') if p.is_file() and p.name != 'final_artifacts_manifest.json'))
    manifest = {'status': 'PASS', 'date': '2026-12-11', 'text_sha256': digest(TXT), 'report_sha256': digest(REPORT), 'runtime_executed': False, 'cleanup_performed': False, 'files': [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in sorted(set(final_paths), key=str)]}
    write_json(E / 'final_artifacts_manifest.json', manifest)
    print(json.dumps({'status': 'PASS', 'rows': 4048, 'bytes': TXT.stat().st_size, 'text_sha256': digest(TXT), 'evidence_files': len(manifest['files']), 'report': str(REPORT)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
