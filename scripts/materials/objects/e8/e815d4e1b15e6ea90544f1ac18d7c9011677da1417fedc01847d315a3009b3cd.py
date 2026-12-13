raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from layout_text import Planner
from audit_beasts import PROFILE
v = sorted({unmark(r['target']) for r in load(WORK / 'baseline_audit/all_strings.json') if r['opcode'] in {p['name'] for p in PROFILE.values()} and r['parameter'] == 0})
print(v)
from build_bws_patch import CPK
a = CPK(str(BASE / 'SYSTEM.CPK'))
print([e['name'] for e in a.entries if e['name'].endswith(('.txt', '.csv'))])
a.f.close()
from verify_beasts_wrap import BeastsRenderer
p = Planner()
r = BeastsRenderer((WORK / 'native_v101/main.patched.flat').read_bytes(), [(WORK / 'fonts_full' / n).read_bytes() for n in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')])
for t in ('~BP~天地j，心#n世间。', '~BP~#Scale[1.05]天地j，心#n世间。'):
    z = r.render(t, call_site=272132, font_size=32, spacing=-3, padding=156)
    print(t, 'PREDICT', [(q, p.width(q)) for q in unmark(t).split('#n')], z)
