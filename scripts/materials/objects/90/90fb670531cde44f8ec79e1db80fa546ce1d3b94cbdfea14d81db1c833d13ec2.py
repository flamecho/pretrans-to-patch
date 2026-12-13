"""Version the font corpus after the remaining local script translations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import copy
import json
import sys
from pathlib import Path
import build_production_fonts_20261204 as production

def main():
    source = production.CORPUS
    target = source.with_name('production_font_corpus_20261204_r2.json')
    if target.exists():
        raise FileExistsError(target)
    baseline = production.read_json(source)
    document = copy.deepcopy(baseline)
    proposals = production.AUDIT / 'script_visible_translation_proposals_20261204.json'
    rows = production.read_json(proposals)['items']
    before = set(baseline['required_characters'])
    after = before | {c for x in rows for c in x['target'] if ord(c) >= 32}
    document.update({'generated': production.stamp(), 'previous_corpus': str(source), 'previous_corpus_sha256': production.sha(source), 'previous_required_character_count': len(before), 'required_characters': ''.join(sorted(after, key=ord)), 'required_character_count': len(after), 'new_characters': sorted(after - before, key=ord), 'new_character_locations': {c: [x['location'] for x in rows if c in x['target']] for c in sorted(after - before, key=ord)}})
    document['inputs'].append({'path': str(proposals), 'sha256': production.sha(proposals)})
    document['input_records'][proposals.name] = len(rows)
    sys.path.insert(0, _ptp_config.value('input_bb1a63a644'))
    from fontTools.ttLib import TTFont
    for key, record in document['selected_faces'].items():
        with TTFont(record['path'], lazy=True) as font:
            cmap = font.getBestCmap()
        missing = [c for c in after if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
        if missing:
            raise ValueError(f'Selected face lacks final script characters: {key}/{missing}')
        record['missing'], record['missing_count'] = ([], 0)
    production.write_json(target, document)
    print(json.dumps({'status': 'PASS', 'characters': len(after), 'added': sorted(after - before), 'sha256': production.sha(target)}, ensure_ascii=True))
if __name__ == '__main__':
    main()
