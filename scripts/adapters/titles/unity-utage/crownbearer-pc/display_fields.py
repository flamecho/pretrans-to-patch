"""Crownbearer Unity PC: extract reviewed display columns from an Utage chapter tree."""
import argparse
import hashlib
import json
from pathlib import Path

DISPLAY_COLUMNS = {'Localize': ['Japanese'], 'ImpTbl{}': ['love_50', 'love_35', 'love_20', 'love_10', 'love_0', 'love_m10', 'love_m20', 'love_m35', 'love_m50'], 'DicTbl{}': ['name', 'text'], 'Dic2Tbl{}': ['name', 'text'], 'Nickname1Tbl{}': ['name'], 'Nickname2Tbl{}': ['name'], 'ShoppingTbl{}': ['name'], 'ParamTbl{}': ['name'], 'CharaTbl{}': ['name'], 'EveHistoryTbl{}': ['cname', 'ename', 'nickname'], 'EveCountTbl{}': ['name'], 'SelectRecordTbl{}': ['title', 'record'], 'SaveMsgTbl{}': ['text'], 'SurveyTbl{}': ['name'], 'ResultTbl{}': ['name'], 'PlaceTbl{}': ['placename'], 'OpponentTbl{}': ['name'], 'NameTbl{}': ['chara', 'place', 'calendar', 'kanji', 'param', 'training', 'param_ad', 'param_replace', 'result', 'family', 'age', 'job', 'sex', 'emotion', 'end', 'event_titlle', 'enemy', 'words'], 'EndrollTbl{}': ['text'], 'BattlemsgTbl{}': ['text'], 'SystemmsgTbl{}': ['text'], 'MemoryTbl{}': ['text'], 'SelectTbl{}': ['text', 'hint'], 'EventTbl{}': ['name'], 'SceneGallery': ['Title'], 'Sound': ['Title']}

def extract(chapter):
    if not isinstance(chapter, dict) or not isinstance(chapter.get('settingList'), list):
        raise ValueError('Expected the decoded Utage chapter object with settingList')
    fields, unknown, skipped = [], [], []
    for grid_ordinal, grid in enumerate(chapter['settingList']):
        if not isinstance(grid.get('name'), str) or not isinstance(grid.get('rows'), list) or not grid['rows']:
            raise ValueError('Malformed setting grid')
        sheet = grid['name'].split(':')[-1]
        rows = grid['rows']
        header = rows[0].get('strings')
        if not isinstance(header, list) or not all(isinstance(s, str) for s in header):
            raise ValueError('Invalid header strings')
        if sheet not in DISPLAY_COLUMNS:
            unknown.append({'source_grid': grid['name'], 'grid_ordinal': grid_ordinal,
                            'sheet': sheet, 'columns': header, 'rows': len(rows)-1})
            continue
        wanted = DISPLAY_COLUMNS[sheet]
        if len(set(header)) != len(header):
            raise ValueError('Duplicate header columns')
        for ordinal, row in enumerate(rows[1:], 1):
            if row.get('isEmpty') or row.get('isCommentOut'):
                continue
            index = row.get('rowIndex')
            strings = row.get('strings')
            if not isinstance(index, int) or not isinstance(strings, list) or not all(isinstance(s, str) for s in strings):
                raise ValueError('Malformed setting row')
            if sheet.endswith('{}') and index < 3:
                continue
            for column in wanted:
                if column not in header or len(strings) <= header.index(column):
                    continue
                text = strings[header.index(column)]
                if not text:
                    continue
                if text.startswith('●'):
                    skipped.append({'source_grid': grid['name'], 'grid_ordinal': grid_ordinal,
                                    'sheet': sheet, 'row': index, 'row_ordinal': ordinal,
                                    'column': column, 'reason': 'special marker; review separately'})
                    continue
                fields.append({'source_grid': grid['name'], 'grid_ordinal': grid_ordinal,
                               'sheet': sheet, 'row': index, 'row_ordinal': ordinal, 'column': column,
                               'resource_key': strings[0] if strings else '', 'source': text})
    return {'fields': fields, 'unprofiled_sheets': unknown, 'skipped_special_fields': skipped,
            'scope': 'Reviewed settings display columns only; story, managed literals and UI components require separate extraction',
            'runtime_tested': False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('chapter_json', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve() == args.chapter_json.resolve():
        parser.error('output must be a new file')
    raw = args.chapter_json.read_bytes()
    result = extract(json.loads(raw.decode('utf-8-sig')))
    result['source_sha256'] = hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

if __name__ == '__main__':
    main()
