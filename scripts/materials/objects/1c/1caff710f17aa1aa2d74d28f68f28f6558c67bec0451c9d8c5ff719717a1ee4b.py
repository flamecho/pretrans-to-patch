import json, sys, collections
from timeline import load

def load_texts(path='nodework/texts.json'):
    T = {}
    for l in open(path, encoding='utf8'):
        o = json.loads(l)
        T[o['id']] = o
    return T

def sprite_events(frames):
    """Yield (frameIndex, depth, charId) for each NEW text placement."""
    prev = {}
    for i, (f, lb) in enumerate(frames):
        for dep in sorted(f):
            ch = f[dep]
            if ch is None:
                continue
            if prev.get(dep) != ch:
                yield (i, dep, ch)
        prev = dict(f)

def main():
    d, tags, sprites, root = load()
    T = load_texts()
    seq = []
    seen_ctx = []

    def expand(charId, ctx, depth_guard=0):
        if depth_guard > 6:
            return
        if charId in sprites:
            for i, dep, ch in sprite_events(sprites[charId]):
                expand(ch, ctx + [(charId, i)], depth_guard + 1)
        elif charId in T:
            seq.append((ctx, charId))
    for i, (f, lb) in enumerate(root):
        for dep in sorted(f):
            ch = f[dep]
            if ch is None:
                continue
            expand(ch, [(('root', i, lb), None)])
    print('total events', len(seq))
    out = []
    for ctx, cid in seq:
        if out and out[-1][1] == cid:
            continue
        out.append((ctx, cid))
    print('after dedupe', len(out))
    ids = collections.Counter((c for _, c in out))
    print('distinct ids', len(ids), 'reused>1', sum((1 for v in ids.values() if v > 1)))
    for ctx, cid in out[:40]:
        txt = ''.join((r['s'] for r in T[cid]['recs']))
        print(cid, repr(txt[:70]), 'ctx', ctx[:2])
if __name__ == '__main__':
    main()
