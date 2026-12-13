raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle
G = pickle.load(open('h1_mapG.pkl', 'rb'))['mapping']
for c in [6, 12, 14, 35, 41, 45, 54, 81, 17, 2, 15, 16, 18, 19, 23, 29, 36, 40, 44, 47, 48, 49, 51, 55, 56, 66, 72, 75, 76, 80, 83, 84, 85, 87, 89]:
    print('%02x=%r' % (c, G.get(c, '?')))
