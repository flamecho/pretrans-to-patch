raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import datetime
import hashlib
import json
from pathlib import Path
import re
ROOT = Path(__file__).parent
SOURCE = json.loads((ROOT / 'main_monologue_source.json').read_text(encoding='utf-8'))
OUTPUT = ROOT / 'manual_monologue_32_63.json'

def save_batch(translations):
    current = json.loads(OUTPUT.read_text(encoding='utf-8')) if OUTPUT.exists() else []
    merged = {item['index']: item for item in current}
    for index, (title, text) in translations.items():
        source = next((item for item in SOURCE if item['index'] == index))
        text = text.replace('\r\n', '\n').strip('\n').replace('\n\n', '\r\n\r\n')
        ending = re.search('(?:\\r\\n|\\r|\\n)+$', source['text'])
        if ending:
            text += ending.group()
        source_paragraphs = source['text'].split('\r\n\r\n')
        target_paragraphs = text.split('\r\n\r\n')
        assert len(source_paragraphs) == len(target_paragraphs), (index, len(source_paragraphs), len(target_paragraphs))
        for paragraph, (original, translated) in enumerate(zip(source_paragraphs, target_paragraphs)):
            assert re.findall('[㌣㌫㍊]', original) == re.findall('[㌣㌫㍊]', translated), (index, paragraph, 'name markers')
        assert not re.search('[\u3040-ヿ]', title + text), (index, 'Japanese kana remains')
        merged[index] = {'index': index, 'source_sha256': source['source_sha256'], 'title': title, 'text': text, 'provenance': '本模型直接补译'}
    records = [merged[index] for index in sorted(merged)]
    OUTPUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    completed = ', '.join((str(index) for index in sorted(merged)))
    progress = f'# 本篇神话独白32–63直接补译进度\n\n更新时间：{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n范围：32–63，共32项。\n方式：本模型逐篇直接补译，未使用外部翻译服务。\n已完成：{len(records)}/32；索引：{completed}\n每项已检查空行分段数量、逐段动态姓名标记序列、源哈希字段及原文结尾换行。\n正文与标题已检查无日文假名残留。\nruntime_tested: false\n'
    (ROOT / 'direct_translation_32_63_进度.md').write_text(progress, encoding='utf-8')
    print(f'Saved and verified {len(records)}/32 entries')
