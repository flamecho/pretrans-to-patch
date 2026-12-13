"""Extract story text (dialogue + choices + on-screen title cards) from
Cliché - Critical Change (Flash/AS2 projector, single SWF).

Line model (code-level, L0):
  * scene order  = root timeline frame labels + PlaceObject2 order
                   prologue -> sprite 2640, introduction -> 2971,
                   day_001 -> 6047, ending -> 8148
  * inside a scene: one click = one frame on which a new text object is placed
    at the message-box position (9844, 4540).  The speaker plate is a separate
    text object at (9844, 3440) -> dropped.
  * choice options = text objects in the choice panel (x = 23570), ordered by
    placement y descending.  The row 60 twips above an option is that option's
    stat annotation -> dropped.
  * location title cards = text objects at (22798, 32458).
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
import dec, sim
BOX_X = 9844
BOX_Y = (4300, 4900)
NARR_Y = 16024
NAME = (9844, 3440)
TITLE_CARD = (22798, 32458)
CHOICE_X = 23570
EFFECT_DY = 60
BOOT = re.compile('^CLICK ANYWHERE TO (CONTINUE|START)$')
STAT = re.compile('\\b(Boredom|Stress|Wisdom|Charm|Spirit|Intelligence|Femininity|Masculinity)\\b\\s*[+-]?\\d', re.I)
ENDDAY = re.compile('End of Day', re.I)

def close(a, b, tol=1):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol

def frames_of(sid, start_label=None, stop_label=None):
    """Return list of (frame, state) where state = depth -> [cid, matrix]."""
    ev = sim.timeline(sid)
    depth = {}
    out = []
    started = start_label is None
    for fr, kind, pl in ev:
        if kind == 'label':
            if not started and pl == start_label:
                started = True
            elif started and stop_label and (pl == stop_label):
                break
            continue
        if not started:
            continue
        if kind == 'remove':
            depth.pop(pl, None)
            continue
        if kind != 'place':
            continue
        d_, cid, mat, fl = pl
        old = depth.get(d_)
        if cid is None:
            if mat is not None and old:
                old[1] = mat
            continue
        newmat = mat if mat is not None else old[1] if old else (0, 0)
        depth[d_] = [cid, newmat]
        snap = {k: list(v) for k, v in depth.items()}
        if out and out[-1][0] == fr:
            out[-1] = (fr, snap)
        else:
            out.append((fr, snap))
    return out

def scene_items(sid, start_label=None, stop_label=None):
    frames = frames_of(sid, start_label, stop_label)
    items = []
    prev_body = None
    run = None
    last_title = None
    for fr, state in frames:
        body = None
        choices = []
        titles = []
        for d_, (cid, mat) in sorted(state.items()):
            if cid not in dec.TEXTS:
                continue
            t = sim.text_of(cid)
            if not t:
                continue
            if abs(mat[0] - BOX_X) <= 1 and (BOX_Y[0] <= mat[1] <= BOX_Y[1] or abs(mat[1] - NARR_Y) <= 1):
                body = t
            elif close(mat, TITLE_CARD):
                titles.append(t)
            elif abs(mat[0] - CHOICE_X) <= 1:
                choices.append((cid, mat[1], t))
        if body is not None and body != prev_body:
            if prev_body and (body.startswith(prev_body) or prev_body.startswith(body)):
                if len(body) > len(prev_body):
                    if items and items[-1][1] == 'line' and (items[-1][2] == prev_body):
                        items[-1] = (items[-1][0], 'line', body)
                    prev_body = body
            else:
                items.append((fr, 'line', body))
                prev_body = body
        choices.sort(key=lambda c: -c[1])
        cur = [c[2] for c in choices]
        if cur:
            if run is not None and set(run) <= set(cur):
                run = cur
            else:
                if run:
                    items.append((fr, 'choice', run))
                run = cur
        else:
            if run:
                items.append((fr, 'choice', run))
            run = None
        for t in titles:
            if t != last_title:
                items.append((fr, 'title', t))
                last_title = t
    if run:
        items.append((10 ** 9, 'choice', run))
    return items

def main():
    seq = [(2640, 'prologue', None), (2971, None, None), (6047, None, None), (8148, None, None)]
    rows = []
    for sid, lab, stop in seq:
        sc = scene_items(sid, lab, stop)
        for fr, kind, payload in sc:
            if kind == 'choice':
                for t in payload:
                    t = t.strip()
                    if not t or BOOT.match(t) or STAT.search(t) or ENDDAY.search(t):
                        continue
                    rows.append((sid, fr, 'choice', t))
            else:
                rows.append((sid, fr, kind, payload))
    with open('raw_lines.txt', 'w', encoding='utf-8') as f:
        for sid, fr, kind, t in rows:
            f.write('%d\t%d\t%s\t%s\n' % (sid, fr, kind, t))
    print('rows', len(rows), 'chars', sum((len(t) for *_, t in rows)))
if __name__ == '__main__':
    main()
