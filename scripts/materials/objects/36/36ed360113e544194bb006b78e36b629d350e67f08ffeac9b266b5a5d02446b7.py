"""Record actual closeout stage while long per-file checks run in this turn."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import time
from archive_closeout import CLOSEOUT, record
deadline = time.monotonic() + 1800
while time.monotonic() < deadline:
    receipt = CLOSEOUT / 'cleanup-receipt.json'
    if receipt.exists():
        value = json.loads(receipt.read_text('utf-8-sig'))
        if value.get('status') == 'RECYCLED_AND_VERIFIED':
            break
        record('回收操作已停止等待核对，详见清理回执；没有改用永久删除。')
        break
    if (CLOSEOUT / 'recycle-intent.json').exists():
        record('回收阶段正在执行并核对原路径回执、匹配回收载荷及文件SHA；技能归档和成品保留，不将未完成核验提前记为完成。')
    elif (CLOSEOUT / 'recycle-plan.json').exists():
        record('回收前清点已生成；正在复核归档、受保护成品与当前工作区完整性，尚未记为已清理。')
    else:
        record('仍在对本作临时工作区逐文件读取、SHA与链接/容量预检；原目录和保留成品尚未移动。')
    for _ in range(24):
        if receipt.exists() or (CLOSEOUT / '停止进度记录.flag').exists():
            break
        time.sleep(5)
    if (CLOSEOUT / '停止进度记录.flag').exists():
        break
