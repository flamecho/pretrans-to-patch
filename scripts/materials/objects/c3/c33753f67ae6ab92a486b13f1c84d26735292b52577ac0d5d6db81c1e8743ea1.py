"""从现有 6 部已提取作品（约 17MB 日文）重建 bigram + trigram LM。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, collections, math, pickle
R = _ptp_config.value('input_c1c538c940')
files = ['猛獣たちとお姫様_dialogue.txt', '遥か3運命の迷宮_dialogue.txt', '遥かUltimate_dialogue.txt', '遙かなる時空の中で２_dialogue.txt', '裏語薄桜鬼_dialogue.txt', '裏語薄桜鬼_暁の調べ_dialogue.txt', '遥か3運命の迷宮_system.txt']
texts = []
for f in files:
    try:
        s = open(R + f, encoding='utf-8-sig').read()
        texts.append(s)
        print(f, len(s))
    except Exception as e:
        print(f, 'ERR', e)
corpus = '\n'.join(texts)
print('corpus', len(corpus))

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
tri = collections.Counter()
p2 = None
p1 = None
for ch in corpus:
    c = norm(ch)
    if c is None:
        p2 = p1 = None
        continue
    uni[c] += 1
    if p1 is not None:
        bi[p1, c] += 1
    if p2 is not None:
        tri[p2, p1, c] += 1
    p2 = p1
    p1 = c
V = len(uni)
tot = sum(uni.values())
print('uni', V, 'bi', len(bi), 'tri', len(tri))
loguni = {c: math.log((uni[c] + 0.5) / (tot + 0.5 * V)) for c in uni}
FLOOR = math.log(0.01 / tot)
logbi = {}
for (a, b), n in bi.items():
    logbi[a, b] = math.log((n + 0.1) / (uni[a] + 0.1 * V))
logtri = {}
for (a, b, c), n in tri.items():
    if n < 2:
        continue
    logtri[a, b, c] = math.log((n + 0.1) / (bi[a, b] + 0.1 * V))
print('kept tri', len(logtri))
pickle.dump({'uni': uni, 'logbi': logbi, 'logtri': logtri, 'loguni': loguni, 'FLOOR': FLOOR, 'nbi': len(bi), 'ntri': len(logtri)}, open(_ptp_config.value('input_b1a714423a'), 'wb'))
print('saved lm2.pkl')
