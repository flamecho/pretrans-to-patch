raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, re
items = json.load(open(_ptp_config.value('input_b4f5650521'), encoding='utf-8'))
NAME = re.compile("^[A-Za-z?][A-Za-z0-9 ?.'\\-]{0,15}:$")
DROP_EXACT = {'FIN', 'NEXT', 'REPLAY', 'CLOSE', 'BACK', 'RETURN', 'SAVE', 'LOAD', 'HELP', 'NOTE', 'MENU', 'YES', 'NO', 'QUIT', 'RETRY', 'GO!', 'SUCCESS!', 'FAILURE', 'CONTINUE', 'PLAY', 'SFX', 'MORE GAMES', 'ZEIVA INC', 'SAVE GAME', 'LOAD GAME', 'PASSWORD', 'ENTER PASSWORD:', 'TRAIN PSYCHOKINESIS', 'TRAIN CLAIRVOYANCE', 'TRAIN TELEPATHY', 'SUNDAY', 'MONDAY'}
LOC = re.compile('^(CORRIDOR|CLASSROOM|COMPUTER LAB|OFFICE|SCIENCE LAB|LIBRARY|CAFETERIA)$')
SYS = re.compile('^(REPLAY TIPS|ENDING \\d\\d/09|MISCELLANEOUS|DATA \\d\\d$|Match \\d of the same kinds!|Remember this sequence|Press GO!|What is the correct sequence\\?)')
DIG = re.compile('^\\d+$')
ranges = [(322, 533), (1730, 9726)]
kept = []
for x in items:
    if not any((a <= x['tag'] <= b for a, b in ranges)):
        continue
    t = x['text'].strip()
    if not t:
        continue
    if NAME.match(t):
        continue
    if t in DROP_EXACT:
        continue
    if LOC.match(t):
        continue
    if SYS.match(t):
        continue
    if DIG.match(t):
        continue
    if re.fullmatch('[A-Z]', t):
        continue
    if t in ('DIRECTED BY MIRAGE', 'ART & STORY BY MIRAGE & NITAROU', '2010 - 2012 © ZEIVA INC PRODUCTION'):
        continue
    kept.append((x['tag'], t))
print('kept raw', len(kept))
out = []
for tag, t in kept:
    if out:
        prev = out[-1][1]
        if t == prev:
            continue
        if t.startswith(prev) and len(t) > len(prev):
            out[-1] = (tag, t)
            continue
    out.append((tag, t))
print('after collapse', len(out))
with open(_ptp_config.value('input_9b7a341110'), 'w', encoding='utf-8') as f:
    for tag, t in out:
        f.write(t + '\n')
print('chars', sum((len(t) for _, t in out)))
