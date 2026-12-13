"""Save/reopen UI-only output in memory and independently compare untouched data."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, sys
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P), str(P.parent)]
from build_ui import DATA, apply_ui, verify_ui, write_metadata
import UnityPy

def main():
    files = ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')
    envs = {f: UnityPy.load(str(DATA / f)) for f in files}
    originals = {f: {o.path_id: o.get_raw_data() for o in e.objects} for f, e in envs.items()}
    report = apply_ui(envs)
    meta = P / 'candidate_global-metadata.dat'
    write_metadata(meta)
    reopened = {}
    untouched = 0
    changed = {}
    for name, env in envs.items():
        reopened[name] = UnityPy.load(env.file.save())
        changed[name] = []
        intended = set(report['modified_objects'].get(name, []))
        for obj in reopened[name].objects:
            if obj.path_id in intended:
                changed[name].append(obj.path_id)
            else:
                assert obj.get_raw_data() == originals[name][obj.path_id], (name, obj.path_id)
                untouched += 1
        assert set(changed[name]) == intended
    check = verify_ui(reopened, meta)
    check.update(saved_and_reopened=True, unchanged_non_target_objects=untouched, intended_objects=changed, source_files_unchanged=True)
    (P / 'ui_saved_readback_verification.json').write_text(json.dumps(check, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(check, ensure_ascii=False))
if __name__ == '__main__':
    main()
