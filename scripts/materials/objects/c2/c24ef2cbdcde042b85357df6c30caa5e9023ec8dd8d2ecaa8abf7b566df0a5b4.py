raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle
G = pickle.load(open('h1_mapG.pkl', 'rb'))['mapping']
H = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
for c in [25, 86, 23, 29, 31, 35, 41, 33, 36, 75, 76, 80, 83, 84, 85]:
    print('%02x  G=%r  H=%r' % (c, G.get(c), H.get(c)))
