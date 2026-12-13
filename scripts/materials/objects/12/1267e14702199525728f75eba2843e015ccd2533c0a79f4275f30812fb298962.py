"""sync_repo.py —— 把 `dist/pretrans-extractor/` 同步到本地 git clone。

为什么有它：发行包是派生物，仓库只是它的镜像；每次发版都要「重建 → 同步 → 提交」，
手工 `cp -r` 会漏删（旧文件留在仓库里，GitHub 上就多出幽灵文件）。rsync 在 Git Bash 里通常没有。

安全设计（对应「禁先写新文件再按 glob 删旧」那条硬规矩）：
  1. 待删清单**先求值、先打印**，并断言：全部在 REPO 下、且不含 `.git`
  2. 先删后写（不是先写后删），删完才复制
  3. `--dry-run` 只看计划，不动盘

用法:
  python tools/sync_repo.py --dry-run
  python tools/sync_repo.py
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import os
import shutil
import sys
HOME = _ptp_config.value('input_410d383a32')
SRC = os.path.join(HOME, 'dist', 'pretrans-extractor')
REPO = _ptp_config.value('input_3d813cdec1')
NEVER = {'.git'}
REPO_ONLY = {'.gitattributes', '.github'}

def walk(root, repo=False):
    """→ 相对路径列表（文件 + 目录）。repo=True 时额外跳过仓库专有项。"""
    keep = NEVER | (REPO_ONLY if repo else set())
    out = []
    for dp, dn, fn in os.walk(root):
        rel_dir = os.path.relpath(dp, root)
        if rel_dir == '.':
            dn[:] = [d for d in dn if d not in keep]
            fn = [f for f in fn if f not in keep]
        for f in fn:
            out.append(os.path.normpath(os.path.join(rel_dir, f)))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    for d in (SRC, REPO):
        if not os.path.isdir(d):
            sys.exit('目录不存在: ' + d)
    src = set(walk(SRC))
    dst = set(walk(REPO, repo=True))
    add, mod = (sorted(src - dst), sorted(src & dst))
    rm = sorted(dst - src)
    print('== 同步计划 ==')
    print('  源 %s：%d 个文件' % (SRC, len(src)))
    print('  仓库：%d 个文件 → 新增 %d ｜ 覆盖 %d ｜ 删除 %d' % (len(dst), len(add), len(mod), len(rm)))
    for r in add[:12]:
        print('   + ' + r)
    if len(add) > 12:
        print('   + … 另有 %d 个' % (len(add) - 12))
    for r in rm[:12]:
        print('   - ' + r)
    if len(rm) > 12:
        print('   - … 另有 %d 个' % (len(rm) - 12))
    for r in rm:
        p = os.path.abspath(os.path.join(REPO, r))
        assert p.startswith(os.path.abspath(REPO) + os.sep), '越界: ' + p
        assert '.git' not in p.split(os.sep), '危险: ' + p
    if a.dry_run:
        print('\n（--dry-run：未改动）')
        return 0
    for r in rm:
        os.remove(os.path.join(REPO, r))
    for dp, dn, fn in os.walk(REPO, topdown=False):
        if os.path.abspath(dp) == os.path.abspath(REPO):
            continue
        if any((k in dp.split(os.sep) for k in NEVER | REPO_ONLY)):
            continue
        if not os.listdir(dp):
            os.rmdir(dp)
    for r in sorted(src):
        s, d = (os.path.join(SRC, r), os.path.join(REPO, r))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)
    print('\n已同步：删 %d ｜ 写 %d' % (len(rm), len(src)))
    return 0
if __name__ == '__main__':
    sys.exit(main())
