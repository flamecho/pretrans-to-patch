"""Read-only format adapter, bound explicitly to this title's native source."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import importlib.util
import struct
import sys
from project import *
sys.path.insert(0, str(EXTRACTION))
sys.path.insert(0, str(ROOT / 'tools'))
spec = importlib.util.spec_from_file_location('moratorium_historical_adapter', ROOT / 'tools/build_tsukikage_patch.py')
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
adapter.TITLE_ID = TITLE.lower()
adapter.BUILD_ID = load(WORK / 'intake.json')['main']['build_id']
adapter.TITLE_NAME = '月影の鎖 -狂爛モラトリアム-'
adapter.NATIVE_CODE_SIZE = struct.unpack_from('<I', (WORK / 'original/exefs/main').read_bytes(), 24)[0]
