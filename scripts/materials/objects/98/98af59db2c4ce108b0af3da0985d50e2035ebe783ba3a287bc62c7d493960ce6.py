import json, re, sys
from timeline import load
from order import load_texts
from extract import CHAPS
UI_WORDS = {'BACK', 'NEXT', 'CONTACT', 'SUCCESS', 'CLOSE', 'REPLAY', 'EMPTY', 'YES', 'NO', 'PLAY', 'CONTINUE', 'MORE GAMES', 'SAVE', 'LOAD', 'STATUS', 'NOTE', 'WARP', 'OPEN', 'ON', 'OFF', 'AREA', 'DONE', 'COUPLE', 'DUDE TV', 'SHARE          EXTRA', 'ORZ CORPORATE PRIVATE MESSAGE BOARD', 'AEGEA SEA', 'CRETE', 'MINOA', 'SANTO', 'BLUE FOREST', 'RED FOREST', 'SINGING MOUNTAIN', 'PYRAMID ISLE', 'NORTHERN LAND', 'ORZEA KINGDOM', 'SITNALTA', 'FUTURE', 'MIDDLE AGES', 'PRESENT', 'ICE AGE'}
LOC_SPRITES = (1248, 1141, 1131, 1123)
SYS_RE = re.compile("^[A-Za-z' ]{2,60} information (has|have) been (added|updated) (to|in) (the )?STATUS\\.$")
DOTS_RE = re.compile('^(\\* ?)+$')

def text_of(T, cid):
    parts = []
    cur_y = None
    for r in T[cid]['recs']:
        y = r.get('y') or 0
        if y and y != cur_y:
            cur_y = y
            parts.append(' ')
        parts.append(r['s'])
    out = ''.join(parts)
    out = re.sub('[ \\t]+', ' ', out).strip()
    out = re.sub("^([A-Z?][A-Z0-9 '&?.]{0,30}):\\s+", '\\1:', out)
    return out

def is_nameplate(t):
    return ':' not in t and t and (not any((ch.islower() for ch in t)))

def main():
    d, tags, sprites, root = load()
    T = load_texts()
    locs = set()
    for sid in LOC_SPRITES:
        if sid in sprites:
            for f, _ in sprites[sid]:
                for ch in f.values():
                    if ch in T:
                        locs.add(text_of(T, ch))
    for name, sid in CHAPS:
        prev = {}
        for i, (f, lb) in enumerate(sprites[sid]):
            new = [text_of(T, f[dep]) for dep in sorted(f) if f[dep] in T and prev.get(dep) != f[dep]]
            if len(new) > 1 and 'BACK' in new:
                for t in new:
                    if t != 'BACK':
                        locs.add(t)
            prev = dict(f)
    spk = set()
    for cid in T:
        t = text_of(T, cid)
        m = re.match("^([A-Z][A-Z0-9 ']{0,14}):", t)
        if m:
            spk.add(m.group(1))
    stats = {'drop_ui': 0, 'drop_nav': 0, 'drop_nameplate': 0, 'drop_sys': 0}
    per_chapter = []
    for name, sid in CHAPS:
        prev = {}
        events = []
        for i, (f, lb) in enumerate(sprites[sid]):
            new = [(dep, f[dep]) for dep in sorted(f) if f[dep] in T and prev.get(dep) != f[dep]]
            if new:
                events.append((i, new))
            prev = dict(f)
        lines = []
        for ei, (fr, new) in enumerate(events):
            texts = [text_of(T, c) for dep, c in new]
            if all((t in locs for t in texts)) and all((t in locs or t == 'BACK' for t in texts)):
                stats['drop_nav'] += len(texts)
                continue
            for (dep, c), t in zip(new, texts):
                if t in locs or t in UI_WORDS or t in spk or t.startswith('NAVIGATION') or DOTS_RE.match(t) or (len(t) <= 1) or re.fullmatch('\\d+!?', t):
                    stats['drop_ui'] += 1
                    continue
                if SYS_RE.match(t) or t.startswith('REPLAY TIPS') or t.startswith('WRONG PASSWORD') or t.endswith('UNLOCKED!'):
                    stats['drop_sys'] += 1
                    continue
                if is_nameplate(t):
                    nxt = text_of(T, events[ei + 1][1][0][1]) if ei + 1 < len(events) else ''
                    if nxt.startswith(t + ':'):
                        stats['drop_nameplate'] += 1
                        continue
                lines.append(t)
        ded = []
        for t in lines:
            if ded and ded[-1] == t:
                continue
            ded.append(t)
        per_chapter.append((name, ded))
    with open('built.txt', 'w', encoding='utf8') as fo:
        for name, lines in per_chapter:
            for t in lines:
                fo.write(t + '\n')
    print(stats, file=sys.stderr)
    print('total', sum((len(l) for _, l in per_chapter)), file=sys.stderr)
if __name__ == '__main__':
    main()
