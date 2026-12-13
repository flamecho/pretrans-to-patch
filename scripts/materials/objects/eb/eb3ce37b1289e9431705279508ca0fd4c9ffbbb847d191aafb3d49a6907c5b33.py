raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
Path(__file__).resolve().parents[1].joinpath('launcher', 'romfs', 'game').write_bytes(bytes.fromhex('41555247010000000100000000000000'))
