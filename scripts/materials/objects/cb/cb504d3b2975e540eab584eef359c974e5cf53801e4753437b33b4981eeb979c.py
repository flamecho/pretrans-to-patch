raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from package_release import ARCHIVE
pending = load(WORK / 'release_pending.json')
old = Path(pending['archive'])
assert old.parent == ARCHIVE.parent and (not ARCHIVE.exists())
assert old.is_file() and sha(old.read_bytes()) == pending['sha256']
old.rename(ARCHIVE)
pending['archive'] = str(ARCHIVE)
save(WORK / 'release_pending.json', pending)
verified = load(WORK / 'release_verification.json')
verified['archive'] = str(ARCHIVE)
save(WORK / 'release_verification.json', verified)
print(ARCHIVE)
