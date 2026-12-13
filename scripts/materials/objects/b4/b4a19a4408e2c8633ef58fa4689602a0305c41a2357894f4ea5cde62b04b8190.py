"""Prepare supplementary display cells, keeping their internal selector/key intact."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from collections import Counter, defaultdict
import re
import sqlite3
from supplementary_translations import build_lexicon
from prepare_story import restore_macros
from condition_translations import translate_condition
from manual_supplementary import add_manual
BREAK = re.compile('<br\\s*/?>|\\r?\\n')
TAG = re.compile('</?[A-Za-z][^>]*>')
JP = re.compile('[\\u3040-\\u30ff\\uff66-\\uff9f]')

def plain(text):
    return TAG.sub('', text).replace('\n', '').replace('\r', '')

def sentence_parts(text):
    return re.findall('.*?[。！？]+(?:[」』）】”’]+)?|.+$', text)

def main():
    lexicon = add_manual(build_lexicon())
    candidates = load(ANALYSIS / 'translation-candidates.json')
    prepared, pending = ([], [])
    by_table_key = {}
    for row in candidates:
        if row['kind'] in ('choice', 'epilogue', 'battle'):
            key = row['sources'][-1]
            if ':' in key and (not key.startswith(('Op:', 'ED:', 'Chara'))):
                by_table_key.setdefault(key, row)
    special = {}
    for row in candidates:
        if row['kind'] == 'dictionary':
            prefix, target = row['candidate'].split('】', 1)
            key = row['sources'][0]
            special[key, 'name'] = prefix.removeprefix('【')
            special[key, 'text'] = target
        if row['kind'] == 'character_lore':
            target = row['candidate'].split('】', 1)[1]
            chapter = load(ANALYSIS / 'utage/object_795.json')
            grid = next((g for g in chapter['settingList'] if g['name'].endswith(':DicTbl{}')))
            records = {r['strings'][0]: r['strings'][3] for r in grid['rows'][3:] if len(r['strings']) > 3}
            jp_parts = [records[k.split(':')[1]] for k in row['sources']]
            counts = [len(sentence_parts(plain(s))) for s in jp_parts]
            zh_parts = sentence_parts(target)
            if sum(counts) != len(zh_parts):
                pending.append({'kind': 'lore_split', 'sources': row['sources'], 'source': jp_parts, 'target': target, 'jp_sentence_counts': counts, 'zh_sentence_count': len(zh_parts)})
            else:
                begin = 0
                for key, original, count in zip(row['sources'], jp_parts, counts):
                    chosen = ''.join(zh_parts[begin:begin + count])
                    if original.startswith('<br><br>'):
                        chosen = '<br><br>' + chosen
                    special[key, 'text'] = chosen
                    begin += count
    fields = load(ANALYSIS / 'supplementary-table-fields.json')
    for field in fields:
        source, sheet, key, col = (field['source'], field['sheet'], field['key'], field['column'])
        selector = (sheet.removesuffix('{}') + ':' + key, col)
        target, provenance = (None, None)
        if selector in special:
            target, provenance = (special[selector], 'Provided database; grouped paragraph/title mapped to original field')
        elif selector[0] in by_table_key and col == 'text':
            target = by_table_key[selector[0]]['candidate']
            try:
                target = restore_macros(source, target)
            except ValueError as error:
                pending.append({**field, 'reason': str(error), 'candidate': target})
                continue
            provenance = 'Provided database; structural table-key match'
        elif source in lexicon:
            target, provenance = (lexicon[source], 'Directly authored supplementary translation/name glossary')
        elif field['database_candidates']:
            choices = list(dict.fromkeys((t[1] for t in field['database_candidates'])))
            if len(choices) == 1:
                try:
                    target = restore_macros(source, choices[0])
                    provenance = 'Provided database; exact normalized field source'
                except ValueError:
                    target = None
        if target is None:
            if sheet in ('MemoryTbl{}', 'SelectTbl{}', 'NameTbl{}', 'DicTbl{}'):
                target = translate_condition(source, lexicon)
                if target is not None:
                    provenance = 'Directly authored display-label grammar; source keys and program conditions preserved'
        if target is None:
            stripped = re.sub('\\d+$', '', source)
            if col == 'name' and sheet == 'DicTbl{}' and (stripped in lexicon):
                target = lexicon[stripped] + source[len(stripped):]
                provenance = 'Display character name plus original reveal-slot suffix'
        if target is None:
            pending.append(field)
        else:
            prepared.append({**field, 'target_wording': target, 'provenance': provenance})
    write(ANALYSIS / 'supplementary-cells.prepared.json', prepared)
    write(ANALYSIS / 'supplementary-cells.pending.json', pending)
    grouped = defaultdict(list)
    for r in pending:
        if r.get('source') and isinstance(r['source'], str):
            grouped[r.get('sheet', r.get('kind'))].append(r['source'])
    for sheet, values in grouped.items():
        unique = list(dict.fromkeys(values))
        (ANALYSIS / 'supplementary' / (sheet.replace('{}', '') + '.pending.txt')).write_text('\n'.join((f'{i + 1}\t{json.dumps(t, ensure_ascii=False)}' for i, t in enumerate(unique))) + '\n', encoding='utf-8')
    counts = Counter((r.get('sheet', r.get('kind')) for r in pending))
    print(json.dumps({'prepared': len(prepared), 'pending_fields': len(pending), 'pending_by_table': dict(counts)}, ensure_ascii=False, indent=2))
    print('LORE SPLITS', [(r['sources'], r['jp_sentence_counts'], r['zh_sentence_count']) for r in pending if r.get('kind') == 'lore_split'])
if __name__ == '__main__':
    main()
