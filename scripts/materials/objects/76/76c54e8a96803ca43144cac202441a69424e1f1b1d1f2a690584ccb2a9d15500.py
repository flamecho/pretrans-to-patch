raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, re
items = json.load(open(_ptp_config.value('input_18927f99e7'), encoding='utf-8'))
NAME = re.compile("^[A-Za-z?][A-Za-z0-9 ?.'\\-]{0,15}:$")
DROP_EXACT = {'FIN', 'NEXT', 'REPLAY', 'CLOSE', 'BACK', 'RETURN', 'SAVE', 'LOAD', 'HELP', 'NOTE', 'MENU', 'YES', 'NO', 'QUIT', 'RETRY', 'GO!', 'SUCCESS!', 'FAILURE', 'CONTINUE', 'PLAY', 'SFX', 'MORE GAMES', 'ZEIVA INC', 'SAVE GAME', 'LOAD GAME', 'PASSWORD', 'ENTER PASSWORD:', 'TRAIN PSYCHOKINESIS', 'TRAIN CLAIRVOYANCE', 'TRAIN TELEPATHY', 'SUNDAY', 'MONDAY', 'DIRECTED BY MIRAGE', 'ART & STORY BY MIRAGE & NITAROU', '2010 - 2012 © ZEIVA INC PRODUCTION'}
LOC = re.compile('^(CORRIDOR|CLASSROOM|COMPUTER LAB|OFFICE|SCIENCE LAB|LIBRARY|CAFETERIA)$')
SYS = re.compile('^(REPLAY TIPS|ENDING \\d\\d/09|MISCELLANEOUS|DATA \\d\\d$|Match \\d of the same kinds!|Remember this sequence|Press GO!|What is the correct sequence\\?)')
DIG = re.compile('^\\d+$')
ranges = [(322, 533), (1730, 9726)]
sel = []
for x in items:
    if not any((a <= x['tag'] <= b for a, b in ranges)):
        continue
    t = x['text'].strip()
    if not t:
        continue
    if NAME.match(t) or t in DROP_EXACT or LOC.match(t) or SYS.match(t) or DIG.match(t):
        continue
    if re.fullmatch('[A-Z]', t):
        continue
    sel.append(t)

def overlap(a, b):
    m = min(len(a), len(b))
    for k in range(m, 19, -1):
        if a[-k:] == b[:k]:
            return k
    return 0
out = []
prev = None
for t in sel:
    if prev is not None:
        if t == prev:
            continue
        if t.startswith(prev):
            delta = t[len(prev):].strip()
            prev = t
            if delta:
                out.append(delta)
            continue
        k = overlap(prev, t)
        if k:
            d = t[k:].strip()
            prev = t
            if d:
                out.append(d)
            continue
    out.append(t)
    prev = t
print('lines', len(out), 'chars', sum((len(x) for x in out)))
open(_ptp_config.value('input_2fffd7bc79'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
