"""Read native Lua popup origins and separate physical text surfaces."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import functools
import re
from pathlib import Path
from inventory_text import tokenize
W = Path(__file__).resolve().parent

@functools.lru_cache(maxsize=None)
def source(member):
    return (W / 'source' / member).read_bytes().decode('utf-8-sig')

@functools.lru_cache(maxsize=None)
def popup_literals(member):
    ts = list(tokenize(source(member)))
    found = {}
    for i in range(len(ts) - 4):
        if [t['value'] for t in ts[i:i + 4]] != ['SystemDialog', ':', 'Open', '(']:
            continue
        args = []
        depth = 0
        start = i + 4
        for j in range(start, len(ts)):
            t = ts[j]
            v = t['value']
            if t['kind'] == 'char':
                if v in '({[':
                    depth += 1
                elif v in ')}]':
                    if v == ')' and depth == 0:
                        args.append(ts[start:j])
                        break
                    depth -= 1
                elif v == ',' and depth == 0:
                    args.append(ts[start:j])
                    start = j + 1
        if len(args) < 4:
            continue
        x = ''.join((t['value'] for t in args[2]))
        y = ''.join((t['value'] for t in args[3]))
        for t in args[1]:
            if t['kind'] == 'str':
                found[t['start']] = (x, y)
    return found

def config_for(r, defaults):
    kind = r['layout']
    spec = defaults[kind]
    if r['category'] in ('save_title', 'save_subtitle'):
        return (spec, 'native save-dialog text field; native OS lays out the string')
    if r['category'] == 'chapter_summary':
        return ((15, 740, 2), 'chapter track_bg: (0,58), 754x130; text (5,110), next controls y192')
    if r['category'] == 'movie_label':
        return ((16, 400, 1), 'movie label at (530,335), screen right 960, 30 px margin')
    if r['source'].startswith('BONUS STORY %03d'):
        return ((16, 440, 3), 'bonus unlock format at y210; expanded title origin and width checked individually')
    if r['category'] == 'bonus_title':
        tail = source(r['member'])[r['end']:r['end'] + 100]
        m = re.search('posX\\s*=\\s*(\\d+)', tail)
        x = int(m[1]) if m else 260
        return ((16, 793 - 8 - x, 2), f'bonus unlock title x{x}, y210; dialog right793, 8 px margin; header consumes one row')
    popup = popup_literals(r['member']).get(r['start']) if kind not in ('body', 'novel', 'choice', 'choice_commander') else None
    if popup:
        x, y = popup
        if x.isdigit() and y.isdigit():
            x, y = (int(x), int(y))
            rows = 3 if y <= 210 else 2
            return ((16, 793 - 8 - x, rows), f'ADV dialog (167,130), 626x280; text ({x},{y}); first button y325')
        if r['member'] == 'script/savedata.lua':
            return ((16, 440, 3), 'bonus unlock format, expanded titles checked individually')
    if r['call'] == 'SysDlg':
        return ((16, 480, 2), 'SysDlg native origins ADV(280,250)/commander(235,230), common safe bound')
    if r['category'] == 'settings':
        return ((18, 720, 1), 'settings text_bg (0,450),960x56; text (130,465), original 18 pt')
    return (spec, 'title-specific native surface; see layout evidence report')
