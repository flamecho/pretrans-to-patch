raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, time, collections, hashlib, struct
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_00e5196195'))
sys.path.insert(0, str(w / 'pythonpkgs'))
import UnityPy
members = [json.loads(x) for x in (w / 'windows_packages' / 'members_manifest.jsonl').read_text(encoding='utf-8').splitlines()]
objects = []
errors = []
totals = collections.Counter()
texts = []
out = w / 'all_textassets'
out.mkdir(exist_ok=True)
started = time.time()
for i, r in enumerate(members, 1):
    if r['type'] != 'UnityFS':
        continue
    p = w / 'windows_packages' / r['archive'] / r['path']
    try:
        e = UnityPy.load(str(p))
        c = collections.Counter((o.type.name for o in e.objects))
        totals.update(c)
        for o in e.objects:
            if o.type.name == 'TextAsset':
                d = o.read()
                b = o.get_raw_data()
                nl = struct.unpack_from('<I', b)[0]
                off = 4 + nl + 3 & ~3
                size = struct.unpack_from('<I', b, off)[0]
                raw = b[off + 4:off + 4 + size]
                assert len(raw) == size
                f = f"{r['archive']}__{r['path']}__{o.path_id}.bin"
                (out / f).write_bytes(raw)
                texts.append({'bundle_archive': r['archive'], 'bundle_member': r['path'], 'path_id': o.path_id, 'serialized_file': o.assets_file.name, 'name': d.m_Name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'raw_file': f, 'preview': raw[:120].decode('utf-8', 'replace')})
        objects.append({'archive': r['archive'], 'path': r['path'], 'object_count': len(e.objects), 'types': dict(c)})
    except Exception as ex:
        errors.append({'archive': r['archive'], 'path': r['path'], 'error': repr(ex)})
    if i % 1000 == 0:
        print('scanned', i, '/', len(members), 'textassets', len(texts), 'errors', len(errors), 'elapsed_s', round(time.time() - started, 1), flush=True)
with (w / 'bundle_object_manifest.jsonl').open('w', encoding='utf-8', newline='\n') as f:
    for r in objects:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
report = {'bundles_scanned': len(objects), 'objects_by_type': dict(totals), 'textassets': texts, 'errors': errors, 'elapsed_s': round(time.time() - started, 2)}
(w / 'textasset_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('COMPLETE', json.dumps(report, ensure_ascii=False), flush=True)
