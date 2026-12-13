raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
exec(open(_ptp_config.value('input_b79f1c6c6c'), encoding='utf-8').read().split('best,bestM=run_sa')[0])
M = np.load(_ptp_config.value('input_298a43f90e')).copy()
best, bestM = run_sa(M, 6000000, 0.15, 0.008, 'S7')
np.save(_ptp_config.value('input_939e644e68'), bestM)
print('FINAL7:', round(best / nn.sum(), 4))
