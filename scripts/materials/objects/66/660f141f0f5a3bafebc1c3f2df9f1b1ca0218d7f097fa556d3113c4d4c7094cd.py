raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapG.pkl', 'rb'))['mapping']

def dump(idx, expected):
    mid, b = msgs[idx]
    print('=== idx %d (id %d) expected: %s' % (idx, mid, expected))
    m = 0
    out = []
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            two = b[m:m + 2]
            try:
                ch = two.decode('cp932')
            except:
                ch = '?'
            out.append('%s(k)' % ch)
            m += 2
        else:
            out.append('%02x=%s' % (x, mp.get(x, '?')))
            m += 1
    print('   ' + ' '.join(out))
for idx, exp in [(2, 'うーん、いい天気。絶好の入学式日和だね。'), (3, 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。'), (4, 'ねぇ、待って〜！'), (5, 'あっ、詩紋くん。おはよう。'), (6, 'よかった、追いついた。今日、入学式なんでしろう')]:
    dump(idx, exp)
