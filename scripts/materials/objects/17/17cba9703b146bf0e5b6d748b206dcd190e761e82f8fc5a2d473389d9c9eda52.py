raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
from build_name_menu_fix import BASE, STAGE, REGRESSION
import subprocess

def main():
    compiler = Path(_ptp_config.value('input_b5f182d0d0'))
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    source = (ANALYSIS / 'regression-choice-loading-20261207/VerifyManagedV8.cs').read_text(encoding='utf-8')
    old = 'modified.Count!=(name=="Utage.dll"?4:8)||added.Count!=(name=="Utage.dll"?6:3)'
    new = 'modified.Count!=(name=="Utage.dll"?4:10)||added.Count!=(name=="Utage.dll"?6:4)'
    assert source.count(old) == 1
    verifier = REGRESSION / 'VerifyManagedV9.cs'
    verifier.write_text(source.replace(old, new), encoding='utf-8')
    executable = helpers / 'VerifyManagedV9.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', '/main:VerifyManaged', f'/out:{executable}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(verifier), str(ROOT / 'PatchManaged.cs')], check=True)
    subprocess.run([str(executable), str(DATA / 'Managed'), str(STAGE / 'Managed'), str(REGRESSION / 'managed-independent-verification.v9.json'), str(ANALYSIS / 'managed-transform-config.v7.json')], check=True)
    exporter = helpers / 'VerifyNameMenuV9.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{exporter}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(ROOT / 'VerifyNameMenu.cs')], check=True)
    subprocess.run([str(exporter), str(BASE / 'Managed/Assembly-CSharp.dll'), str(STAGE / 'Managed/Assembly-CSharp.dll'), str(STAGE / 'Managed/Utage.dll'), str(REGRESSION / 'actual-name-menu-il.v9.json')], check=True)
if __name__ == '__main__':
    main()
