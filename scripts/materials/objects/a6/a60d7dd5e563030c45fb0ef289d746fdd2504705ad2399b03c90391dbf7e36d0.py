"""扫描 UnityFS 打包文件，输出类型直方图 + TextAsset 名（找剧本载体）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, glob, collections
import UnityPy
root = sys.argv[1]
out = open(sys.argv[2], 'w', encoding='utf-8')
files = sorted(glob.glob(os.path.join(root, '*.bundle'))) + sorted(glob.glob(os.path.join(root, '**', '*.asset'), recursive=True))
for p in files:
    try:
        env = UnityPy.load(p)
    except Exception as e:
        out.write('%s\tLOADFAIL\t%s\n' % (os.path.basename(p), e))
        out.flush()
        continue
    cnt = collections.Counter()
    names = []
    for o in env.objects:
        tn = o.type.name
        cnt[tn] += 1
        if tn == 'TextAsset' and len(names) < 8:
            try:
                names.append(o.read().m_Name)
            except Exception:
                names.append('?')
    out.write('%s\t%d\t%s\t%s\n' % (os.path.basename(p), os.path.getsize(p), ','.join(('%s:%d' % kv for kv in cnt.most_common())), '|'.join(names)))
    out.flush()
out.close()
print('done')
