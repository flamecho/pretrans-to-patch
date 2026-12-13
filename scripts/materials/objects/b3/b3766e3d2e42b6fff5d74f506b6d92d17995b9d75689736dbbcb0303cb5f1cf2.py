raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_504e4c9015'))
import haruka_extract as hx
vm = hx.load_varmap(_ptp_config.value('input_8ba2374b6a'))
an = hx.load_addrnames(_ptp_config.value('input_8fff2e6a61'))
print('varmap', len(vm), '| addrnames', len(an))
print('M[0][0:6]=', an[0:6])
print('M[1][0]=', an[24], 'M[5][0]=', an[120])
lines = hx.from_event_sce(_ptp_config.value('input_3d106f21ed'), _ptp_config.value('input_292140818a'), vm, an)
print('lines:', len(lines))
t1 = [l for l in lines if l == 'おい、望美？']
t2 = [l for l in lines if l == '春日先輩。']
t3 = [l for l in lines if '敦盛さん〓' in l or '〓' in l]
print('T1 おい、望美？:', t1)
print('T2 春日先輩。:', t2[:2])
print('T3 〓 remaining:', len(t3), t3[:3])
print('将臣くん、もうチャイム鳴ったよ:', [l for l in lines if 'チャイム鳴ったよ' in l])
print('＄ remaining:', sum((1 for l in lines if '＄' in l)))
print('￠ remaining:', sum((1 for l in lines if '￠' in l)))
print('￡ remaining:', sum((1 for l in lines if '￡' in l)))
print('！？ lines:', sum((1 for l in lines if '！？' in l)), '| ！！ lines:', sum((1 for l in lines if '！！' in l)), '| ？！ lines:', sum((1 for l in lines if '？！' in l)))
print('十二月十日:', [l for l in lines if '十二月十日' in l])
print('望美 lines:', sum((1 for l in lines if '望美' in l)))
import random
random.seed(4)
for l in random.sample(lines, 8):
    print('  ', l[:56])
