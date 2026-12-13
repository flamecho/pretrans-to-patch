raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes, sys
from ctypes import wintypes
_get = ctypes.windll.kernel32.GetShortPathNameW
for p in sys.argv[1:]:
    buf = ctypes.create_unicode_buffer(1024)
    n = _get(p, buf, 1024)
    print(repr(p), '=>', buf.value if n else 'FAIL')
