"""Append the current task status every 180 seconds, using explicit UTF-8."""
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
from pathlib import Path
import os
import time
ROOT = Path(_ptp_config.value('input_65616bca20'))
STATUS = ROOT / '任务进度状态.txt'
LOG = Path(_ptp_config.value('input_e25009349c'))
PID = ROOT / 'tools/task_progress_logger.pid'

def main():
    PID.write_text(str(os.getpid()), encoding='ascii')
    deadline = time.monotonic() + 180
    while STATUS.exists():
        time.sleep(max(0, deadline - time.monotonic()))
        if not STATUS.exists():
            break
        detail = STATUS.read_text(encoding='utf-8-sig').strip()
        if detail:
            stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
            with LOG.open('a', encoding='utf-8', newline='\n') as stream:
                stream.write(f'\n- {stamp}：{detail}\n')
        deadline += 180
if __name__ == '__main__':
    main()
