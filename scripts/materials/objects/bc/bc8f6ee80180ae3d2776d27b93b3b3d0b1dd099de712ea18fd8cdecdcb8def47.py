"""Collect display-field candidates independently from the old story export."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from collections import Counter, defaultdict
import re
import sqlite3
import unicodedata
DISPLAY_COLUMNS = {'Localize': ['Japanese'], 'ImpTbl{}': ['love_50', 'love_35', 'love_20', 'love_10', 'love_0', 'love_m10', 'love_m20', 'love_m35', 'love_m50'], 'DicTbl{}': ['name', 'text'], 'Dic2Tbl{}': ['name', 'text'], 'Nickname1Tbl{}': ['name'], 'Nickname2Tbl{}': ['name'], 'ShoppingTbl{}': ['name'], 'ParamTbl{}': ['name'], 'CharaTbl{}': ['name'], 'EveHistoryTbl{}': ['cname', 'ename', 'nickname'], 'EveCountTbl{}': ['name'], 'SelectRecordTbl{}': ['title', 'record'], 'SaveMsgTbl{}': ['text'], 'SurveyTbl{}': ['name'], 'ResultTbl{}': ['name'], 'PlaceTbl{}': ['placename'], 'OpponentTbl{}': ['name'], 'NameTbl{}': ['chara', 'place', 'calendar', 'kanji', 'param', 'training', 'param_ad', 'param_replace', 'result', 'family', 'age', 'job', 'sex', 'emotion', 'end', 'event_titlle', 'enemy', 'words'], 'EndrollTbl{}': ['text'], 'BattlemsgTbl{}': ['text'], 'SystemmsgTbl{}': ['text'], 'MemoryTbl{}': ['text'], 'SelectTbl{}': ['text', 'hint'], 'EventTbl{}': ['name'], 'SceneGallery': ['Title'], 'Sound': ['Title']}

def norm(text):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', text))

def main():
    db = sqlite3.connect('file:' + (ANALYSIS / 'translation.sqlite').as_posix() + '?mode=ro', uri=True)
    donors = defaultdict(list)
    for rid, source, translations in db.execute('SELECT id,source,machineTrans FROM artificialtrans'):
        text = json.loads(translations).get('rengong', '')
        if text:
            donors[norm(source)].append((rid, text))
    db.close()
    chapter = load(ANALYSIS / 'utage/object_795.json')
    fields = []
    for grid in chapter['settingList']:
        sheet = grid['name'].split(':')[-1]
        header = grid['rows'][0]['strings']
        for row in grid['rows'][1:]:
            if row['isEmpty'] or row['isCommentOut']:
                continue
            if sheet.endswith('{}') and row['rowIndex'] < 3:
                continue
            for col in DISPLAY_COLUMNS.get(sheet, []):
                if col not in header or len(row['strings']) <= header.index(col):
                    continue
                text = row['strings'][header.index(col)]
                if not text or text.startswith('●') or (not re.search('[A-Za-z\\u3040-\\u30ff\\u3400-\\u9fff]', text)):
                    continue
                key = norm(re.sub('<[^>]*>', '', text))
                possible = donors.get(key, [])
                fields.append({'sheet': sheet, 'row': row['rowIndex'], 'column': col, 'key': row['strings'][0], 'source': text, 'database_candidates': possible})
    write(ANALYSIS / 'supplementary-table-fields.json', fields)
    summaries = {}
    out = ANALYSIS / 'supplementary'
    out.mkdir(exist_ok=True)
    for sheet in DISPLAY_COLUMNS:
        subset = [r for r in fields if r['sheet'] == sheet]
        unique = list(dict.fromkeys((r['source'] for r in subset)))
        summaries[sheet] = {'fields': len(subset), 'unique': len(unique), 'database_matched': sum((bool(r['database_candidates']) for r in subset))}
        lines = [f'{i + 1}\t{json.dumps(s, ensure_ascii=False)}' for i, s in enumerate(unique)]
        (out / (sheet.replace('{}', '') + '.txt')).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    write(ANALYSIS / 'supplementary-summary.json', summaries)
    print(json.dumps(summaries, ensure_ascii=False, indent=2))
    monos = {r['path_id']: r for r in load(ANALYSIS / 'components/level0.mono.json')}
    transforms = load(ANALYSIS / 'components/level0.transforms.json')
    gameobjects = load(ANALYSIS / 'components/level0.gameobjects.json')
    by_go = {t['m_GameObject']['m_PathID']: (pid, t) for pid, t in transforms.items()}
    chains = []
    for pid in (7364, 6465, 6821, 6122):
        item = monos[pid]
        go = item['tree']['m_GameObject']['m_PathID']
        chain = []
        trans_id, trans = by_go[go]
        while True:
            chain.append({'transform': trans_id, 'gameobject': trans['m_GameObject']['m_PathID'], 'name': gameobjects[str(trans['m_GameObject']['m_PathID'])]['m_Name'], 'tree': trans})
            parent = trans['m_Father']['m_PathID']
            if not parent:
                break
            trans_id, trans = (str(parent), transforms[str(parent)])
        chains.append({'text_path_id': pid, 'component': item, 'ancestors': chain})
    write(ANALYSIS / 'message-rect-evidence.json', chains)
    for ch in chains:
        print('TEXT RECT', ch['text_path_id'], [(r['name'], r['tree'].get('m_SizeDelta'), r['tree'].get('m_AnchorMin'), r['tree'].get('m_AnchorMax')) for r in ch['ancestors']])
    progress('界面与动态文字盘点', ['已静态检查Assembly-CSharp及Utage的托管方法和文字引用，未执行游戏代码。', f'设置表可见候选{len(fields)}处；独立保存菜单、帮助、回想条件、姓名、默认值与显示框证据，继续逐项判定显示/内部键用途。', '发现主角姓名和第一人称在旧提取中被展开为默认值；回填必须恢复原动态宏，不能把“雷哈特/我”固定写死。'])
if __name__ == '__main__':
    main()
