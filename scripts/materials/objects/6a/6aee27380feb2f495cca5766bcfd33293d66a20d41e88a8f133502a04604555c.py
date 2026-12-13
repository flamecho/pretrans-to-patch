"""_trans 清理 · 脚本资产归集 (2026-10-03)

把 tmp*/baw 中的脚本与小文档归集到 tools/_archive/<src>/（保留相对路径），
随后才删除原目录。规则:
  - *.py / *.cs / *.md           → 全量归集
  - *.json / *.pkl / *.txt / *.log / *.cfg / *.toml / *.yaml  且 < 1MB → 归集
  - 排除 tmp7/kurii（Kuriimu2 源码另行整体移入 tools/kuriimu2_src）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
import shutil
BASE = _ptp_config.value('input_31456b86fb')
DST = os.path.join(BASE, 'tools', '_archive')
DIRS = ['tmp7', 'tmp8', 'tmp9', 'tmp10', 'tmp11', 'tmp12', 'tmp13', 'tmp14', 'tmp15', 'tmp16', 'tmp17', 'tmp19', 'baw']
EXTS_FULL = {'py', 'cs', 'md'}
EXTS_SMALL = {'json', 'pkl', 'txt', 'log', 'cfg', 'toml', 'yaml'}
LIMIT = 1024 * 1024

def keep(fn, sz):
    ext = fn.lower().rsplit('.', 1)[-1] if '.' in fn else ''
    if ext in EXTS_FULL:
        return True
    if ext in EXTS_SMALL and sz < LIMIT:
        return True
    return False
grand_n = 0
grand_sz = 0
for d in DIRS:
    src_root = os.path.join(BASE, d)
    if not os.path.isdir(src_root):
        print(f'{d}: [不存在，跳过]')
        continue
    n = 0
    total = 0
    for root, dirs, files in os.walk(src_root):
        rel = os.path.relpath(root, src_root)
        if rel.split(os.sep)[0] == 'kurii':
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(root, f)
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            if not keep(f, sz):
                continue
            rp = f if rel == '.' else os.path.join(rel, f)
            dst = os.path.join(DST, d, rp)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
            n += 1
            total += sz
    grand_n += n
    grand_sz += total
    print(f'{d}: 归集 {n} 个文件, {total / 1024:.0f} KB')
print(f'--- 合计: {grand_n} 个文件, {grand_sz / 1024 / 1024:.1f} MB ---')
print('DONE')
