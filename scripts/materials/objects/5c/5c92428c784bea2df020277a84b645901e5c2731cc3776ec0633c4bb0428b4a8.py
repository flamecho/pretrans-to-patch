raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
s = open(_ptp_config.value('input_d26d9e1cda'), encoding='utf-8').read()
old = "    if 0x3040<=o<=0x30FF or 0x4E00<=o<=0x9FFF or 0x3000<=o<=0x303F or 0xFF00<=o<=0xFFEF or ch in 'ぁぃぅぇぉっゃゅょ' :"
new = '    if 0x3040<=o<=0x30FF or 0x4E00<=o<=0x9FFF or 0x3000<=o<=0x303F or 0xFF00<=o<=0xFFEF or 0x2010<=o<=0x2027 or 0x2032<=o<=0x203B:'
assert old in s
s = s.replace(old, new)
open(_ptp_config.value('input_d26d9e1cda'), 'w', encoding='utf-8').write(s)
print('patched')
