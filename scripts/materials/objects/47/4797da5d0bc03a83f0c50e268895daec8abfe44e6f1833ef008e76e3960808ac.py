raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
D = _ptp_config.value('input_4c599fa4df')
p = os.path.join(D, '薔薇に隠されしヴェリテ_資料・システムテキスト.txt')
lines = open(p, encoding='utf-8-sig').read().split('\n')
cur = None
cnt = {}
for l in lines:
    if l.startswith('■'):
        cur = l
        cnt[cur] = 0
    elif cur and l.strip():
        cnt[cur] += 1
for k, v in cnt.items():
    print('%5d  %s' % (v, k))
m = [x for x in open(os.path.join(D, '薔薇に隠されしヴェリテ_全文本.txt'), encoding='utf-8-sig').read().split('\n') if x]
print()
print('main lines', len(m))
print('リーゼ:', sum((1 for x in m if 'リーゼ' in x)), ' フォルスター:', sum((1 for x in m if 'フォルスター' in x)))
print('♥:', sum((x.count('♥') for x in m)))
print('longest', max((len(x) for x in m)))
