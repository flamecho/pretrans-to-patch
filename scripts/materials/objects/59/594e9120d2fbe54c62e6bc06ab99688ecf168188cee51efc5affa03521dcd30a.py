raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from verify_beasts_wrap import BeastsRenderer, nameplate_frames
from beasts_variants import FULL, NICK
r = BeastsRenderer((WORK / 'native_v101/main.patched.flat').read_bytes(), [(WORK / 'fonts_full' / n).read_bytes() for n in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')])
proof = []
for label in (FULL, NICK, '理夏德', '卢德维克', '自定义名字', '塔楼上的卫兵一号', '尤泽夫和卢德维克', 'A·理夏德'):
    for idx in (1, 2):
        phases, width, expected, fits = nameplate_frames(r, label, idx, 28)
        assert all((abs(v['x'] - expected) < 0.002 for v in phases.values())), (label, idx, phases, expected)
        proof.append({'label': label, 'font': idx, 'phases': phases, 'width': width, 'expected_x': expected, 'fits': fits})
save(WORK / 'candidate/native_verification/nameplate_proof.json', {'fixtures': proof, 'runtime_tested': False})
progress('名札两条原生绘制路径已用默认名、自定义名及长角色名逐项复核，切换与常驻阶段使用相同居中位置。')
