raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, collections, math, json, pickle
texts = []
for f in ['はかれなはーと.txt', 'リアフェレス.txt', '新装版ハートの国のアリス.txt', '遥か3Ultimate.txt', '遥か4.txt', 'PossessionMagenta.txt']:
    try:
        s = open(_ptp_config.value('input_f70be83e17') + f, encoding='utf-8-sig').read()
        texts.append(s)
        print(f, len(s))
    except Exception as e:
        print(f, 'ERR', e)
corpus = '\n'.join(texts)

def norm(ch):
    o = ord(ch)
    if ch == '\n':
        return '\n'
    if 12352 <= o <= 12543 or 19968 <= o <= 40959 or 12288 <= o <= 12351 or (65280 <= o <= 65519) or (8208 <= o <= 8231) or (8242 <= o <= 8251):
        return ch
    if ch.isascii() and ch.isalnum():
        return ch
    return None
uni = collections.Counter()
bi = collections.Counter()
prev = None
for ch in corpus:
    c = norm(ch)
    if c is None:
        prev = None
        continue
    uni[c] += 1
    if prev is not None:
        bi[prev, c] += 1
    prev = c
print('unigram types:', len(uni), 'bigram types:', len(bi))
V = len(uni)
tot_uni = sum(uni.values())
loguni = {c: math.log((uni[c] + 0.5) / (tot_uni + 0.5 * V)) for c in uni}
FLOOR = math.log(0.01 / tot_uni)
logbi = {}
for (a, b), n in bi.items():
    logbi[a, b] = math.log((n + 0.1) / (uni[a] + 0.1 * V))

def lp(a, b):
    if a not in uni:
        return FLOOR
    v = logbi.get((a, b))
    if v is None:
        return loguni.get(b, FLOOR) - math.log(1)
    return v
pickle.dump({'uni': uni, 'logbi_keys': list(logbi.items()), 'loguni': loguni, 'FLOOR': FLOOR, 'lp_sample': lp('の', 'は')}, open(_ptp_config.value('input_4b78daf0ad'), 'wb'))
print('sample lp(の,は):', lp('の', 'は'), 'floor:', FLOOR)
print('top uni:', uni.most_common(25))
