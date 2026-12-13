import json, re, sys
from timeline import load
from order import load_texts
CHAPS = [('prologue', 869), ('chapter_01_01', 1714), ('chapter_01_02', 2171), ('chapter_01_03', 2501), ('chapter_02_01', 2794), ('chapter_02_02', 3116), ('chapter_02_03', 3502), ('chapter_02_04', 3864), ('chapter_02_05', 4217), ('chapter_03_01', 5337), ('chapter_03_02', 6197), ('chapter_03_03', 7640), ('chapter_03_04', 8309), ('chapter_03_05', 9255), ('chapter_04_01', 10231), ('chapter_04_02', 11068), ('chapter_04_03', 12645), ('chapter_04_04', 13705), ('chapter_04_05', 15335), ('chapter_05_01', 16168), ('chapter_05_02', 16876), ('chapter_05_03', 18104), ('chapter_05_04', 19105), ('chapter_05_05', 19648), ('chapter_06_01', 19812), ('chapter_06_02', 20019), ('chapter_06_03', 20182), ('chapter_06_04', 20614), ('chapter_06_05', 20835), ('bonus_01', 20981), ('bonus_02', 21130), ('bonus_03', 21248), ('bonus_04', 21397), ('bonus_05', 21458), ('side', 22109)]

def text_of(T, cid):
    return ''.join((r['s'] for r in T[cid]['recs']))

def chapter_events(sprites, T, sid):
    """Return list of (frame, [(depth, charId)], kind) where kind='single' or 'multi'."""
    out = []
    prev = {}
    for i, (f, lb) in enumerate(sprites[sid]):
        new = [(dep, f[dep]) for dep in sorted(f) if f[dep] in T and prev.get(dep) != f[dep]]
        if new:
            out.append((i, new, 'multi' if len(new) > 1 else 'single'))
        prev = dict(f)
    return out

def main():
    d, tags, sprites, root = load()
    T = load_texts()
    res = {}
    for name, sid in CHAPS:
        res[name] = chapter_events(sprites, T, sid)
        print(name, sid, 'events', len(res[name]), 'frames', len(sprites[sid]), file=sys.stderr)
    json.dump({k: v for k, v in res.items()}, open('events.json', 'w', encoding='utf8'), ensure_ascii=False)
    with open('draft.txt', 'w', encoding='utf8') as fo:
        for name, sid in CHAPS:
            fo.write(f'##### {name}\n')
            for fr, new, kind in res[name]:
                for dep, cid in new:
                    fo.write(f'{kind}\t{fr}\t{dep}\t{cid}\t{text_of(T, cid)}\n')
    print('done')
if __name__ == '__main__':
    main()
