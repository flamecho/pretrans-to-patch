"""Verify the delivered file against the user-supplied ground truth."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io
REF = _ptp_config.value('text_data_16b0997064').split('\n')
L = io.open(_ptp_config.value('input_7ea7f2e6c2'), encoding='utf-8-sig').read().split('\n')
start = None
for i, l in enumerate(L):
    if l.startswith('うーん、いい天気'):
        start = i
        break
print('ground-truth block found at line', start + 1)
ok = 0
for k, want in enumerate(REF):
    got = L[start + k]
    if got == want:
        ok += 1
    else:
        print('DIFF line %d' % (start + k + 1))
        print('  got : %s' % got)
        print('  want: %s' % want)
print('matched %d/%d' % (ok, len(REF)))
