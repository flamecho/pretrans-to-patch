raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re, os

def jp_utf8(b):
    try:
        s = b.decode('utf-8')
    except Exception:
        s = b.decode('utf-8', 'replace')
    return len(re.findall('[\\u3040-\\u30ff\\u4e00-\\u9fff\\uff00-\\uffef]', s))
for fn in sys.argv[1:]:
    b = open(fn, 'rb').read()
    print(fn, len(b), 'utf8jp=', jp_utf8(b))
