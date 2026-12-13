raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle
G = pickle.load(open('h1_mapG.pkl', 'rb'))['mapping']
H = dict(G)
b1 = {6: '、', 12: 'ー', 14: 'あ', 23: 'く', 29: 'さ', 25: 'け', 54: 'ね', 80: 'ょ', 81: 'よ', 86: 'ろ', 45: 'つ'}
b2 = {17: 'え', 21: 'き', 33: 'じ', 36: 'せ', 50: 'ど', 57: 'ば', 66: 'べ', 70: 'ぽ', 72: 'み', 75: 'も', 76: 'ゃ', 83: 'り', 84: 'る', 85: 'れ', 87: 'わ'}
H.update(b1)
H.update(b2)
pickle.dump({'mapping': H}, open('h1_mapH.pkl', 'wb'), -1)
print('H codes=', len(H))
print('batch1 fixed:', {'%02x' % k: b1[k] for k in b1})
print('batch2 fixed:', {'%02x' % k: b2[k] for k in b2})
