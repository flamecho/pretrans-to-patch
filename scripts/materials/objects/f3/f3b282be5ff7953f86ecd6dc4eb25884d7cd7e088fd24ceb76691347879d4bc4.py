raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_86650ecc56'))
import haruka_extract as hx
vm = hx.load_varmap(_ptp_config.value('input_b597822eca'))
lines = hx.from_event_sce(_ptp_config.value('input_a4507fe16e'), _ptp_config.value('input_781f3f352c'), vm)
print('lines:', len(lines))
ok1 = any((l == '将臣くん、もうチャイム鳴ったよ。ほら。' for l in lines))
ok2 = any((l == 'けど寝てばっかりの割には将臣くんてテストの点数いいよね。' for l in lines))
print('句1 exact:', ok1)
print('句2 exact:', ok2)
ph = [l for l in lines if '〓' in l]
print('〓 lines:', len(ph))
for l in ph[:8]:
    print('  〓:', repr(l[:60]))
bad = [l for l in lines if '望美望美' in l or '将臣くん将臣くん' in l]
print('double-name artifacts:', len(bad))
import re
weird = [l for l in lines if re.search('望美[、はをが]望美', l)]
print('other adjacent-name weird:', len(weird))
