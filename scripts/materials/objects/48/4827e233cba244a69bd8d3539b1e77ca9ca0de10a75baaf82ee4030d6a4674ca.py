raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
p = Path(_ptp_config.value('input_b9716bcb45'))
s = p.read_text(encoding='utf-8')
for name in ['WAS.ScenarioController::expandScript', 'WAS.ScenarioController::requestScript', 'WAS.ScenarioController::nextScript', 'WAS.WASmessage::play', 'WAS.WASmessage::TextUpdate', 'WAS.WASselectlabel::play', 'WAS.WASutil::scriptClsForname', 'WAS.TextController::init', 'WAS.ScriptLauncherController::showSelect', 'WAS.ScriptLauncherController::selectComplete']:
    key = 'METHOD ' + name + ' '
    a = s.find(key)
    if a < 0:
        continue
    b = s.find('\nMETHOD ', a + 1)
    if b < 0:
        b = len(s)
    block = s[a:b]
    out = Path(_ptp_config.value('input_091b1792b2')) / (name.replace('::', '_').replace('.', '_') + '.txt')
    out.write_text(block, encoding='utf-8')
    print(name, 'lines=', block.count('\n'), 'file=', out)
