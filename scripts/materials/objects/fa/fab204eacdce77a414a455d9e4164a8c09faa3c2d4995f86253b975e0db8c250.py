"""Complete donor Japanese leftovers before the final wording freeze."""
import _ptp_source_config_c2377310ae as _ptp_config
from project import *
CORRECTIONS = _ptp_config.value('corrections_0fa36a94c2')

def main():
    review = json.loads((WORK / 'body_kana_residual_review.json').read_text('utf8'))
    records = {r['id']: r for r in json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))}
    ledger = []
    for index, target in CORRECTIONS.items():
        item = review[index]
        for rid in item['records']:
            r = records[rid]
            assert r['target'] == item['target'], rid
            assert target.count('%name%') == r['source'].count('%name%'), rid
            ledger.append({'id': rid, 'source': r['source'], 'old_target': r['target'], 'target': target, 'reason': 'Complete untranslated donor residues and contextual names before final wrap freeze', 'provenance': 'direct_context_review_donor_correction'})
    save(WORK / 'body_residual_corrections.json', ledger)
    save(DURABLE / '剧情残余日文补译校正.json', {'corrections': ledger, 'retained_kaomoji_review_indices': [6, 11, 37], 'note': 'Kana ノ/つ inside original emoticons are retained as graphical expressions. ra行 transliterates the phonetic-order term; 金条 restores the contextual gold-bar wordplay. Wording is refrozen before soft-wrap only edits.'})
    log(f'全文残余扫描补译校正{len(ledger)}条、{len(CORRECTIONS)}种残余措辞，含一处后半整句日文、姓名和语气词。颜文字中的原始符号保留；先重新冻结译文，再执行纯软换行，变更均单独登记。')
if __name__ == '__main__':
    main()
