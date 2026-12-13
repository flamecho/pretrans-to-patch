raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from pathlib import Path
import sys
w = Path(_ptp_config.value('input_7e15f48f66'))
sys.path.insert(0, str(w / 'scripts'))
from fetch_font_reselection import github_file, DEST
from inspect_baseline import progress
for name in ('OTF/SimplifiedChinese/SourceHanSansSC-Normal.otf', 'LICENSE.txt'):
    target = DEST / 'SourceHanSans350' / Path(name).name
    github_file('adobe-fonts/source-han-sans', name, '2.005R', target)
    progress('新增官方细字重对照已下载并校验：' + target.name)
