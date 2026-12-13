raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import importlib.util
from project import *
from package_release import ARCHIVE
p = Path(_ptp_config.value('input_31a1903445'))
spec = importlib.util.spec_from_file_location('beasts_zip_verify', p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
report = m.verify(ARCHIVE, 'SHA256SUMS.txt', ['atmosphere/', 'docs/', 'licenses/', '安装说明.txt'])
save(WORK / 'generic_zip_verification.json', report)
print(report)
