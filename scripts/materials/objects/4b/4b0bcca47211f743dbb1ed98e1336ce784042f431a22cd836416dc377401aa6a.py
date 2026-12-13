raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
import datetime
import hashlib
import json
from pathlib import Path
import re
root = Path(__file__).parent
source_path = root / 'main_monologue_source.json'
output_path = root / 'manual_monologue_32_63.json'
sources = {item['index']: item for item in json.loads(source_path.read_text(encoding='utf-8'))}
translations = json.loads(output_path.read_text(encoding='utf-8'))
assert [item['index'] for item in translations] == list(range(32, 64))
records = []
for item in translations:
    original = sources[item['index']]
    assert set(item) == {'index', 'source_sha256', 'title', 'text', 'provenance'}
    assert item['source_sha256'] == original['source_sha256']
    assert item['provenance'] == '本模型直接补译'
    assert item['title'] and item['title'] != original['title']
    source_paragraphs = original['text'].split('\r\n\r\n')
    translated_paragraphs = item['text'].split('\r\n\r\n')
    assert len(source_paragraphs) == len(translated_paragraphs)
    assert all((paragraph.strip() for paragraph in translated_paragraphs))
    for source_paragraph, translated_paragraph in zip(source_paragraphs, translated_paragraphs):
        assert re.findall('[㌣㌫㍊]', source_paragraph) == re.findall('[㌣㌫㍊]', translated_paragraph)
    assert not re.search('[\u3040-ヿ]', item['title'] + item['text'])
    assert not re.search('(?<!\\r)\\n|\\r(?!\\n)', item['text'])
    source_ending = re.search('[\\r\\n]*$', original['text']).group()
    translated_ending = re.search('[\\r\\n]*$', item['text']).group()
    assert source_ending == translated_ending
    records.append({'index': item['index'], 'source_sha256': item['source_sha256'], 'paragraph_count': len(source_paragraphs), 'name_markers': re.findall('[㌣㌫㍊]', item['text']), 'source_hash_field_matches': True, 'paragraphs_and_markers_match': True, 'ending_newlines_match': True, 'no_japanese_kana': True})
report = {'verified_at': datetime.datetime.now().isoformat(timespec='seconds'), 'count': len(translations), 'range': [32, 63], 'paragraph_count': sum((record['paragraph_count'] for record in records)), 'source_file_sha256': hashlib.sha256(source_path.read_bytes()).hexdigest(), 'output_file_sha256': hashlib.sha256(output_path.read_bytes()).hexdigest(), 'provenance': '本模型直接补译', 'runtime_tested': False, 'entries': records}
(root / 'manual_monologue_32_63_validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
progress = root / 'direct_translation_32_63_进度.md'
progress.write_text(f"# 本篇神话独白32–63直接补译完成\n\n更新时间：{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n完成范围：32–63，32/32项标题与全文，均由本模型直接补译。\n未使用外部翻译API/模型API，未启动游戏，未修改其他资源或共享脚本。\n独立验证：{report['paragraph_count']}{_ptp_config.value('text_data_420b731400')}{report['output_file_sha256']}\n输出：manual_monologue_32_63.json\n验证：manual_monologue_32_63_validation.json\nruntime_tested: false\n", encoding='utf-8')
print(json.dumps({key: report[key] for key in ['count', 'paragraph_count', 'output_file_sha256', 'runtime_tested']}, ensure_ascii=False))
