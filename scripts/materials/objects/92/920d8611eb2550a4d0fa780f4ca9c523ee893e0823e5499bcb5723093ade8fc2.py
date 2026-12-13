raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct, sys, re
sys.path.insert(0, _ptp_config.value('input_e3bd4f1bad'))
from probe import hlzs
