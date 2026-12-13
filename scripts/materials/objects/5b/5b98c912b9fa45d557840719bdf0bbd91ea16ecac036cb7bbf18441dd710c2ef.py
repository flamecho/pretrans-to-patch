"""Account for current UI, all locale-table columns and visible native literals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import json
import re
import zipfile
from continue_intake import W, ROOT, PATCH, PREFIX, save, progress
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen

def main():
    required = json.loads((W / 'final_required_characters.json').read_text('utf8'))
    corpus = set(required['required'])
    additions = []

    def collect(s):
        s = re.sub('/[a-z_]+/|</?(?:color|b|i|size|material)[^>]*>', '', s)
        corpus.update((c for c in s if c.isprintable() and (not c.isspace())))
    for r in json.loads((W / 'ui_baseline_review.json').read_text('utf8')):
        collect(r['current'])
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    edits = {(r['member'], r['row'], r['field']): r['target'] for r in ledger['csv']}
    with zipfile.ZipFile(PATCH) as z:
        for name, cols in [('localize.csv', [1]), ('localize_name.csv', [1]), ('album_data.csv', [1, 3, 5])]:
            member = 'Data/StreamingAssets/' + name
            raw = z.read(PREFIX + member) if PREFIX + member in z.namelist() else (ROOT / member).read_bytes()
            for i, line in enumerate(raw.decode('utf-8-sig').splitlines()[1:], 2):
                cells = line.split(',')
                for j in cols:
                    collect(edits.get((member, i, j), cells[j]))
    native = json.loads((W / 'metadata_japanese_xrefs.json').read_text('utf8'))
    supplements = {r['index']: r for r in ledger['metadata']}
    classified = []
    for r in native:
        owners = sorted(set((x['method'] for x in r['references'])))
        if r['index'] in supplements:
            status = 'visible_supplement'
            collect(supplements[r['index']]['target'])
        elif r['source'] != r['current']:
            status = 'retained_current_chinese'
            collect(r['current'])
        elif owners == ['PrologueMain..ctor']:
            status = 'name_input_filter_dictionary_not_displayed'
        elif any((r['source'].startswith(p) for p in ['AdvRun:', 'AdvRurn:', '選択肢 :', '週計算 st=', '未設定の名前', '当てはまらない値'])) or r['source'] in ['を既読', ' : を既読', ' : エンドを既読', ' :\tへ進行']:
            status = 'debug_or_invalid_script_diagnostic'
        elif owners and all((o == 'OHLib.getItemText' for o in owners)):
            status = 'dormant_other_title_template_tables'
        elif not owners:
            status = 'framework_unicode_culture_or_unresolved_scan_lead'
        else:
            status = 'retained_already_chinese_or_shared_ideograph'
            collect(r['current'])
        classified.append(dict(index=r['index'], source=r['source'], current=r['current'], owners=owners, classification=status))
    assert '�' not in corpus
    extra = ''.join(sorted(corpus - set(required['required'])))
    fonts = json.loads((W / 'full_font_bake_audit.json').read_text('utf8'))['fonts']
    for r in fonts:
        font = TTFont(r['path'])
        cmap = font.getBestCmap()
        assert not [c for c in corpus if ord(c) not in cmap], r['label']
        gs = font.getGlyphSet()
        for c in corpus:
            pen = BoundsPen(gs)
            gs[cmap[ord(c)]].draw(pen)
            assert pen.bounds is not None, (r['label'], c)
    save(W / 'full_visible_corpus_coverage.json', dict(required=''.join(sorted(corpus)), required_count=len(corpus), initially_frozen_scenario_ui_and_supplements_count=required['required_count'], extra_locale_and_retained_native_characters=extra, all_five_final_faces_covered=True, runtime_tested=False))
    save(W / 'native_literal_coverage_decisions.json', dict(counts=dict(Counter((r['classification'] for r in classified))), entries=classified, scope_note='Linear module literal references are discovery leads, not a proof of absence. Reconciled with Japanese CSVs, all 89 Text-bearing and 9 untyped level0 components; image text excluded.', runtime_tested=False))
    defaults = {r['source']: r for r in native if r['source'] in {'関口', 'マユ', 'ロビン'} and any((x['method'] == 'AdvRun..cctor' for x in r['references']))}
    assert {k: r['current'] for k, r in defaults.items()} == _ptp_config.value('text_mapping_a77dfed915')
    save(W / 'visible_surface_completion.json', dict(scenario_scripts=891, fields=58611, choices=450, unity_text_components=89, untyped_level0_components=9, locale_tables=['localize.csv', 'localize_name.csv', 'album_data.csv'], default_initializers={k: r['current'] for k, r in defaults.items()}, name_macros_retained=True, images_excluded=True, donor_api_called=False, full_fixed_repertoire=len(corpus), runtime_tested=False))
    progress(f'菜单/名称/相册全显示列与原生既有译文追加核验：固定可见字集共{len(corpus)}字符，五种最终字体均覆盖；默认关口/真由/罗宾核对实际初始化索引，过滤词与调试文字分列留档。')
    print('Full visible corpus', len(corpus), 'added audit chars', repr(extra))
if __name__ == '__main__':
    main()
