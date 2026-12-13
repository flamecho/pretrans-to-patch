raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import io
p = 'tools/teni_extract.py'
s = open(p, encoding='utf-8').read()
s = s.replace("ZM = re.compile(r'^_ZM[0-9a-fA-F]{5,6}\\((.*)\\)$')", "ZM = re.compile(r'^_ZM[0-9a-fA-F]{5,6}\\((.*)$')")
s = s.replace("SELR = re.compile(r'^_SELR\\(\\d+,(.*)\\)$')", "SELR = re.compile(r'^_SELR\\(\\d+,(.*)$')")
s = s.replace("        for st in t.split(';'):\n            st = st.strip()", "        for st in t.split(';'):\n            st = st.strip().rstrip(')')")
open(p, 'w', encoding='utf-8').write(s)
print('patched')
