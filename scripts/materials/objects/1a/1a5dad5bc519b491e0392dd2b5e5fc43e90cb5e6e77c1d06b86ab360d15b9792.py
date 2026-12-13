from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import runpy
import sys
import types
from pathlib import Path
LAYOUT = Path(_ptp_config.value('input_ba2b64a127'))
BUILD_SCRIPT = LAYOUT / 'build_sullyland_v103.py'

def unavailable_font_operation(*_args, **_kwargs):
    raise RuntimeError('Font helpers are outside this CPK-only build.')
font_module = types.ModuleType('bws_ffu_font')
font_module.read_uf = unavailable_font_operation
font_module.utf8key = unavailable_font_operation
sys.modules['bws_ffu_font'] = font_module
runpy.run_path(str(BUILD_SCRIPT), run_name='__main__')
