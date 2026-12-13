raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_eafbd97df6'))
import haruka_extract as hx
vm = hx.load_varmap(_ptp_config.value('input_cbab457dcf'))
an = hx.load_addrnames(_ptp_config.value('input_a202c2e062'))
print('varmap', len(vm), '| addrnames', len(an))
print('addr[0x16-0x15]=', an[1], '| addr[0x25-0x15]=', an[16])
lines = hx.from_event_sce(_ptp_config.value('input_080170898c'), _ptp_config.value('input_05ba59508b'), vm, an)
print('lines:', len(lines))
ok1 = any((l == '将臣くん、もうチャイム鳴ったよ。ほら。' for l in lines))
ok2 = any((l == 'けど寝てばっかりの割には将臣くんてテストの点数いいよね。' for l in lines))
print('句1 exact:', ok1)
print('句2 exact:', ok2)
ph = [l for l in lines if '〓' in l]
print('〓 lines:', len(ph))
for l in ph[:6]:
    print('  〓:', repr(l[:70]))
import re
bad = [l for l in lines if '望美望美' in l or '将臣くん将臣くん' in l]
print('double-name:', len(bad))
w = [l for l in lines if re.search('望美[、はをが]望美', l)]
print('望美..望美 lines:', len(w))
for l in w[:4]:
    print('  w:', repr(l[:60]))
for t in ['九郎さんと一緒', 'ヒノエくんのアジト', '弁慶さん、その辺']:
    ex = [l for l in lines if t in l]
    print('SAMPLE', t, '->', ex[0][:50] if ex else '(none)')
