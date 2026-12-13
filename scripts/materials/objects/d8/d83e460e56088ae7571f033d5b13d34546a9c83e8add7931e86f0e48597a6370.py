raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections
S = json.load(open('samples.json'))
ctx = collections.defaultdict(collections.Counter)
for pre, g, post in S:
    gb = bytes.fromhex(g)
    if len(gb) == 1:
        b = gb[0]
        ctx[b][pre[-1:] if pre else '', post[:1] if post else ''] += 1
SEED = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が'}
for b in [34, 35, 18, 36, 19, 64, 204, 100, 164, 169, 200, 201, 205, 198, 116, 117]:
    print('=== %02x (%d) ===' % (b, sum(ctx[b].values())))
    for (a, z), c in ctx[b].most_common(8):
        print('   %s [%02x] %s   x%d' % (a, b, z, c))
