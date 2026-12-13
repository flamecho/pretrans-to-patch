raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_6f91307f82'))
import importlib, haruka_extract as hx
importlib.reload(hx)
vm = hx.load_varmap(_ptp_config.value('input_691415af74'))
lines = hx.from_event_sce(_ptp_config.value('input_e8d205b0ed'), _ptp_config.value('input_d328b48523'), vm)
print('lines:', len(lines))
tests = ['チャイム鳴ったよ', 'の割には']
for t in tests:
    for l in lines:
        if t in l:
            print('TEST:', repr(l))
            break
ok1 = any((l == '将臣くん、もうチャイム鳴ったよ。ほら。' for l in lines))
ok2 = any((l == 'けど寝てばっかりの割には将臣くんてテストの点数いいよね。' for l in lines))
print('句1 exact:', ok1)
print('句2 exact:', ok2)
ph = sum((1 for l in lines if '〓' in l))
print('〓 lines:', ph)
bad = [l for l in lines if '望美将臣' in l or '将臣くん望美' in l or '望美望美' in l]
print('double-name artifacts:', len(bad), bad[:5])
