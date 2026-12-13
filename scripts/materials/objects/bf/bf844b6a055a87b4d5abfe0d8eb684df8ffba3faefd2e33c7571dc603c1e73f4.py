"""Collect existing evidence, run the final text checks, and seal a manifest."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
WORK = Path(__file__).resolve().parent
BASE = WORK.parent
EVIDENCE = BASE / '解析报告' / '[JP]Luckydog1+badegg_提取记录_20261211'
REPORT = BASE / '解析报告' / '[JP]Luckydog1+badegg_提取报告.md'
TEXT = BASE / '提取结果' / '[JP]Luckydog1+badegg.txt'
SKILL = Path(_ptp_config.value('input_04b477d5e3'))
QUALITY = EVIDENCE / 'quality_checks'

def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def write(path, data):
    if isinstance(data, (dict, list)):
        data = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if isinstance(data, str):
        data = data.encode('utf-8')
    if path.exists():
        assert path.read_bytes() == data, f'Changed retained artifact: {path}'
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

def load(name):
    return json.loads((EVIDENCE / name).read_text(encoding='utf-8'))

def main():
    QUALITY.mkdir(exist_ok=True)
    current_hash = digest(TEXT)
    assert current_hash == load('metrics.json')['output_sha256'] == load('reading_projection_validation.json')['text_sha256']
    assert load('reading_projection_validation.json')['status'] == 'PASS'
    source_log = json.loads((WORK / 'records_validation.log').read_text(encoding='utf-8'))
    assert source_log['records'] == 55802 and source_log['source_members_reopened'] == 1
    assert source_log['source_sha256'] == load('native_records.json')['source_sha256']
    write(QUALITY / 'records_validation.log', (WORK / 'records_validation.log').read_bytes())
    for name in ('bundle_scan.log', 'extraction_build.log', 'native_flow_audit.log'):
        write(QUALITY / name, (WORK / name).read_bytes())
    for log in (WORK / 'windows_packages').glob('*-extract.log'):
        content = log.read_bytes()
        assert b'Everything is Ok' in content
        write(QUALITY / log.name, content)
    by_id = {x['id']: x for x in load('native_records.json')['records']}
    rows = load('reading_map.json')['rows']

    def reference(row):
        rec = by_id[row['record_ids'][0]]
        return {'txt_line': row['line'], 'record_id': rec['id'], 'scene': rec['scene'], 'source_line': rec['source_line'], 'source_offset': rec['offset'], 'source_end': rec['end'], 'raw_sha256': rec['raw_sha256'], 'branches': rec['branches'], 'native_command': rec.get('native_command'), 'text': row['text']}
    latin = [reference(row) for row in rows if re.search('[A-Za-z]', row['text'])]
    duplicates = []
    for i in range(1, len(rows)):
        first, second = (rows[i - 1], rows[i])
        if first['text'] != second['text']:
            continue
        a = by_id[first['record_ids'][0]]
        b = by_id[second['record_ids'][0]]
        assert a['id'] != b['id'] and a['offset'] != b['offset']
        assert a['branches'][-1]['if_offset'] == b['branches'][-1]['if_offset']
        assert {a['branches'][-1]['arm'], b['branches'][-1]['arm']} == {'true', 'false'}
        duplicates.append({'classification': 'distinct source fields in opposite native conditional arms', 'first': reference(first), 'second': reference(second)})
    symbols = [reference(row) for row in rows if any((ch in row['text'] for ch in '∨≪≫'))]
    assert len(latin) == 5 and len(duplicates) == 12 and (len(symbols) == 2)
    write(QUALITY / 'warning_source_review.json', {'status': 'reviewed; all original source content retained', 'text_sha256': current_hash, 'latin_lines': latin, 'adjacent_duplicates': duplicates, 'nonstandard_symbols': symbols, 'policy': 'No allow suppression; no source text changes; all warnings remain visible in check_text.log.'})
    review = _ptp_config.value('text_data_36d5800e57')
    write(QUALITY / 'warning_source_review.md', review)
    commands = []
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')

    def run_check(tool, args, log_name):
        argv = [sys.executable, '-B', '-X', 'utf8', str(SKILL / 'scripts' / 'extraction' / tool), *map(str, args)]
        proc = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', env=env)
        write(QUALITY / log_name, proc.stdout + proc.stderr)
        commands.append({'argv': argv, 'returncode': proc.returncode, 'log': log_name, 'text_sha256': current_hash, 'report_sha256': digest(REPORT)})
        print(f'{tool}: exit={proc.returncode}; log={log_name}', flush=True)
        assert proc.returncode == 0, proc.stdout + proc.stderr
    run_check('check_text.py', ['--report', REPORT, TEXT], 'check_text.log')
    run_check('wrapup.py', ['--report', REPORT, '--text', TEXT, '--single', '--checked-sha256', current_hash], 'wrapup.log')
    write(QUALITY / 'check_commands.json', {'date': '2026-12-11', 'timezone': 'Asia/Shanghai', 'python': sys.version, 'checks': commands, 'native_validation_reused': {'log': 'records_validation.log', 'reason': 'native records, source and validator unchanged', 'records_sha256': digest(EVIDENCE / 'native_records.json'), 'source_sha256': digest(EVIDENCE / '源字段' / 'scriptDatas.bin')}, 'tools': [{'file': name, 'sha256': digest(SKILL / 'scripts' / 'extraction' / name)} for name in ('extraction_records.py', 'check_text.py', 'wrapup.py')]})
    input_path = Path(_ptp_config.value('input_0dd5bdcd9e'))
    assert input_path.is_file() and input_path.stat().st_size == 6291434494
    write(EVIDENCE / 'checkpoint.json', {'status': 'extraction complete; static validation passed; awaiting user acceptance', 'source_file': str(input_path), 'source_sha256': source_log['source_sha256'], 'text_file': str(TEXT), 'text_sha256': current_hash, 'rows': len(rows), 'report_file': str(REPORT), 'work_directory': str(WORK), 'projection_id': load('metrics.json')['projection_id'], 'runtime_executed': False, 'cleanup_performed': False, 'remaining_scope_work': [], 'acceptance': 'pending user review', 'reproduce': ['extract_luckydog_badegg.py (fresh output only)', 'finalize_reading.py', 'seal_evidence.py'], 'original_input_and_intermediates': 'retained until user acceptance'})
    for script in ('seal_evidence.py', 'finish_report.py'):
        write(EVIDENCE / script, (WORK / script).read_bytes())
    tracked = [TEXT, REPORT, BASE / '解析报告' / 'allow' / '[JP]Luckydog1+badegg.charset']
    tracked.extend((p for p in EVIDENCE.rglob('*') if p.is_file() and p.name != 'final_artifacts_manifest.json'))
    entries = [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in sorted(set(tracked), key=str)]
    manifest = {'date': '2026-12-11', 'text_sha256': current_hash, 'report_sha256': digest(REPORT), 'files': entries, 'runtime_executed': False, 'cleanup_performed': False}
    write(EVIDENCE / 'final_artifacts_manifest.json', manifest)
    for entry in entries:
        assert Path(entry['path']).stat().st_size == entry['bytes']
    print(json.dumps({'status': 'PASS', 'rows': len(rows), 'text_sha256': current_hash, 'manifest_files': len(entries), 'report_sha256': digest(REPORT), 'all_intermediates_retained': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
