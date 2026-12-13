"""Focused semantic review of nonlexical extended cries after the main pass."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import Counter
import sys, json
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_45a4be6424')]
import semantic_layout as s
from bws_ffu_font import read_uf
from prepare_revision import dump

def main():
    s.font = read_uf((WORK / 'fonts/advfont.ffu').read_bytes())
    review = json.loads((WORK / 'phrase_boundary_review.json').read_text('utf-8'))
    wanted = {r['id'] for r in review if 'unresolved_semantic_plan' in r['boundaries']}
    calib = {r['id']: r['normalized_limit'] for r in json.loads((WORK / 'styled_wrap_calibration.json').read_text('utf-8'))}
    changed = {r['id']: r for r in json.loads((WORK / 'soft_wrap_changes.json').read_text('utf-8'))}
    rows = []
    decisions = []
    for line in (WORK / 'layout_fields.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        if r['id'] in wanted:
            limit = calib.get(r['id'], 775 if '~GH~' in r['reviewed'] else 856)
            target, points, falls = s.wrap(r['reviewed'], limit)
            if r['id'] == 'STORY_02/SCRIPT/212.DAT@cmd3593/str0':
                assert s.strip_soft(r['reviewed']) == '~GF~#Scale[1.8]「太好了啊啊啊！！！」'
                target = '~GF~#Scale[1.8]「太好了#n啊啊啊！！！」'
                falls = ['context_reviewed_extended_cry_after_complete_exclamation']
            elif r['id'] == 'STORY_01/SCRIPT/912.DAT@cmd3758/str5':
                assert s.strip_soft(r['reviewed']) == '~GH~#Pos[0,8]#Scale[2.0]「京子啊啊——————！！」'
                falls = ['context_reviewed_sustained_dash_native_wrap']
            assert s.strip_soft(target) == s.strip_soft(r['reviewed'])
            r['layout'] = target
            decisions.append({'id': r['id'], 'text': target, 'reason': 'Sustained nonlexical cry; repeated vowel sounds may continue across lines. Dash-only continuations retain original dramatic pause and native wrapping.', 'residual_plan': falls})
            if target != r['baseline']:
                changed[r['id']] = {'id': r['id'], 'file': r['file'], 'source_field': r['source_field'], 'baseline_field': r['baseline_field'], 'before': r['reviewed'], 'after': target, 'points': points}
        rows.append(r)
    with (WORK / 'layout_fields.jsonl').open('w', encoding='utf-8') as out:
        for r in rows:
            out.write(json.dumps(r, ensure_ascii=False) + '\n')
    dump('extended_cry_review.json', decisions)
    dump('soft_wrap_changes.json', list(changed.values()))
    plan = json.loads((WORK / 'layout_plan.json').read_text('utf-8'))
    pages = [r for r in rows if '~GH~' in r['layout'] or '~GF~' in r['layout']]
    plan['counts']['reflowed_pages'] = sum((r['layout'] != r['reviewed'] for r in pages))
    plan['counts']['inserted_soft_breaks'] = sum((r['layout'].count('#n') for r in pages))
    plan['extended_cry_context_reviews'] = len(decisions)
    dump('layout_plan.json', plan)
    print('focused extended-cry review', len(decisions), 'remaining unsegmented', sum(('unresolved_semantic_plan' in r['residual_plan'] for r in decisions)), flush=True)
if __name__ == '__main__':
    main()
