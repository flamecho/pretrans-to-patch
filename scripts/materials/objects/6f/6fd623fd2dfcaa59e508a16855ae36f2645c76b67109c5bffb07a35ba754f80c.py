raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import os, zipfile
p = os.environ['PATCH_ZIP']
with zipfile.ZipFile(p) as z:
    for i in z.infolist():
        n = i.filename.lower()
        if 'core.lzs' in n or n.endswith('main') or 'nacp' in n or n.endswith('.ips') or ('font' in n) or ('readme' in n) or ('说明' in n):
            print(f'{i.filename}\t{i.file_size}')
        if 'core.lzs' in n:
            out = os.path.join(_ptp_config.value('input_9f7d243b9f'), 'patch_CORE.lzs')
            with open(out, 'wb') as f:
                f.write(z.read(i))
