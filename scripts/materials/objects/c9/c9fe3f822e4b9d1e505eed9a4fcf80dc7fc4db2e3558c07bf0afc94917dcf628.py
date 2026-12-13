raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import difflib, sys

def show(old, new, limit):
    A = open(old, encoding='utf-8').read().split('\n')[:-1]
    B = open(new, encoding='utf-8').read().split('\n')[:-1]
    sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
    n = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'insert' and n < limit:
            n += 1
            print('--- insert @old %d' % i1)
            for x in B[max(0, i1 - 2):i1]:
                print('   ', x)
            for x in B[i1:j2]:
                print(' >>', x)
            if j2 < len(B):
                print('   ', B[j2])
show(_ptp_config.value('input_f5f96256fb'), _ptp_config.value('input_427da9f984'), 3)
show(_ptp_config.value('input_0d311b992a'), _ptp_config.value('input_d5ab10beba'), 2)
