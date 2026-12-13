raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
import subprocess
from build_choice_flow_fix import BASE, STAGE, REGRESSION

def main():
    compiler = Path(_ptp_config.value('input_61ac087fa0'))
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    source = (ROOT / 'VerifyManaged.cs').read_text(encoding='utf-8')
    old = 'if(f.Name!="CrownChineseAliases"||!f.IsStatic||!f.IsPrivate)'
    new = 'if((f.Name!="CrownChineseAliases"&&f.Name!="CrownChineseChoiceSources")||!f.IsStatic||!f.IsPrivate)'
    assert source.count(old) == 1
    source = source.replace(old, new)
    old = 'modified.Count!=(name=="Utage.dll"?4:7)||added.Count!=(name=="Utage.dll"?6:0)'
    new = 'modified.Count!=(name=="Utage.dll"?4:8)||added.Count!=(name=="Utage.dll"?6:3)'
    assert source.count(old) == 1
    source = source.replace(old, new)
    verifier_source = REGRESSION / 'VerifyManagedV8.cs'
    verifier_source.write_text(source, encoding='utf-8')
    executable = helpers / 'VerifyManagedV8.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', '/main:VerifyManaged', f'/out:{executable}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(verifier_source), str(ROOT / 'PatchManaged.cs')], check=True)
    subprocess.run([str(executable), str(DATA / 'Managed'), str(STAGE / 'Managed'), str(REGRESSION / 'managed-independent-verification.v8.json'), str(ANALYSIS / 'managed-transform-config.v7.json')], check=True)
    exporter = helpers / 'VerifyChoiceFlowV8.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{exporter}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(ROOT / 'VerifyChoiceFlow.cs')], check=True)
    subprocess.run([str(exporter), str(DATA / 'Managed/Assembly-CSharp.dll'), str(BASE / 'Managed/Assembly-CSharp.dll'), str(STAGE / 'Managed/Assembly-CSharp.dll'), str(REGRESSION / 'actual-choice-il.v8.json')], check=True)
if __name__ == '__main__':
    main()
