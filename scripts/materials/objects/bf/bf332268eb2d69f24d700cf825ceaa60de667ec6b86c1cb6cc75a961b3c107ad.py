import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_5ad5dc9380'))
from revision_common import *
import gzip, re, sqlite3, zipfile, unicodedata
EMPHASIS = _ptp_config.value('emphasis_a2e920d25d')
CORRECTIONS = _ptp_config.value('corrections_70dc80eb88')
NAME_CORRECTIONS = _ptp_config.value('name_corrections_9d72effbd7')

def normalize(value):
    return ''.join((c for c in unicodedata.normalize('NFKC', value) if not c.isspace()))

def main():
    records = json.loads((WORK / 'visible-revision-input.json').read_text('utf-8'))
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf-8'))
    donors = {}
    with zipfile.ZipFile(intake['donor']['path']) as archive:
        name = next((n for n in archive.namelist() if n.endswith('.sqlite')))
        db = sqlite3.connect(':memory:')
        db.deserialize(archive.read(name, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
        for jp, zh in db.execute("select source,json_extract(machineTrans,'$.rengong') from artificialtrans"):
            if isinstance(zh, str) and zh:
                donors.setdefault(normalize(jp), set()).add(zh)
    changes = []
    matching = []
    for r in records:
        old = r['baseline'].replace('\\', '')
        text = CORRECTIONS.get(r['ordinal'], old)
        reason = []
        if text != old:
            reason.append('当前模型按日文修复旧译文U+FFFD乱码')
        fullwidth = ''.join((chr(ord(c) + 65248) if c.isascii() and (c.isalnum() or c in '/`') else '\u3000' if c == ' ' else c for c in text))
        if fullwidth != text:
            reason.append('原生0xd9540–0xd9584跳过普通ASCII，改用可见全角字符；保留姓名宏')
            text = fullwidth
        if r['ordinal'] in EMPHASIS:
            span = EMPHASIS[r['ordinal']]
            assert text.count(span) == 1, (r['ordinal'], span, text)
            text = text.replace(span, '#' + span + '#', 1)
            reason.append('恢复源#强调色控制，中文语义范围逐项核对；日文数字成语以中文对应范围承接')
        assert text.count('#') == r['text'].count('#'), r
        assert text.count('&') == r['text'].count('&'), r
        assert not '�' in text
        name = NAME_CORRECTIONS.get(r['translated_name'], r['translated_name'])
        if name != r['translated_name']:
            reason.append('补译名札残留日文/繁体并修复重复称谓')
        clean = r['text'].replace('#', '').replace('&', '紘可').replace('\\', '').strip()
        candidates = donors.get(normalize(clean), set())
        compared = old.replace('&', '纮可')
        hit = any((normalize(donor) == normalize(compared) for donor in candidates))
        matching.append({'ordinal': r['ordinal'], 'file': r['file'], 'unique_normalized_source': len(candidates) == 1, 'wording_matches_donor': hit, 'method': 'NFKC whitespace/name-aware candidates, exact wording comparison; explicit corrections separately logged'})
        if reason:
            changes.append({'ordinal': r['ordinal'], 'file': r['file'], 'japanese': r['text'], 'before': old, 'after': text, 'name_before': r['translated_name'], 'name_after': name, 'reasons': reason, 'provenance': 'current_model_source_review_before_layout_freeze'})
        r['frozen'] = text
        r['name_frozen'] = name
    assert len(EMPHASIS) == 46 and sum((r['frozen'].count('#') for r in records)) == 92
    encoded = json.dumps(records, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    frozen_path = WORK / 'frozen-reviewed-messages.json.gz'
    frozen_path.write_bytes(gzip.compress(encoded, mtime=0))
    save(REPORT / 'translation-revision-ledger.json', {'changes': changes, 'wording_frozen_sha256': sha(encoded), 'soft_wrap_changes_permitted_after_this_point': True, 'emphasis_pages': len(EMPHASIS), 'semantic_emphasis_note': '日文数字成语译为自然中文时，对应语义范围着色；未为保留数字而添加原文没有的说明。', 'donor_provenance': intake['donor']['notices'], 'runtime_tested': False})
    save(REPORT / 'translation-donor-matching-audit.json', {'rows': matching, 'match_count': sum((r['wording_matches_donor'] for r in matching)), 'messages': len(matching), 'review_note': '现有成品译文与唯一译库候选逐页比对；已专项检查乱码、动态名、数字强调、半角显示缺陷、名札残留。未声称全库人工逐字校对。'})
    progress(f"{_ptp_config.value('text_data_e8705bb547')}{REPORT / 'translation-revision-ledger.json'}。")
    print(json.dumps({'messages': len(records), 'corrected_records': len(changes), 'donor_wording_matches': sum((r['wording_matches_donor'] for r in matching)), 'frozen_sha256': sha(encoded)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
