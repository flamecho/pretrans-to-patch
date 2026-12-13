raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, sys
p = sys.argv[1]
raw = open(p, 'rb').read()
print('BOM', raw[:3] == b'\xef\xbb\xbf', 'CR', raw.count(b'\r'))
S = raw.decode('utf-8-sig')
L = S.split('\n')[:-1]
print('lines', len(L))
print('FFFD', S.count('�'), 'PUA', len(re.findall('[\\ue000-\\uf8ff]', S)))
print('halfkana', len(re.findall('[\\uff61-\\uff9f]', S)))
br = [l for l in L if '[' in l or ']' in l]
print('brackets', len(br))
for l in br[:10]:
    print('  BR', l[:100])
print('---name prefix---')
for l in L:
    m = re.match('^([^\\s「」（）]{1,12})「', l)
    if m:
        print('  ', m.group(1), '|', l[:40])
print('---dup consecutive---')
d = []
for i in range(1, len(L)):
    if L[i] == L[i - 1] and len(L[i]) > 4:
        d.append(i)
print('dups', len(d))
for i in d[:8]:
    print('  ', i, L[i][:60])
print('---quote unpaired---')
bad = [i for i, l in enumerate(L) if l.count('「') != l.count('」')]
print(len(bad))
for i in bad[:8]:
    print('  ', i, L[i][:60])
print('---long lines---')
lg = [i for i, l in enumerate(L) if len(l) > 200]
print('>200', len(lg), [len(L[i]) for i in lg[:5]])
print('---empty---')
print(sum((1 for l in L if not l.strip())))
