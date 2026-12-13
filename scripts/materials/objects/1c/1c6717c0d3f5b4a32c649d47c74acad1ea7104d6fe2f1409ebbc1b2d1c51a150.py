"""Check the saved name-entry IL prefix with an isolated parameter-read stub."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_default_name_fix import STAGE, REGRESSION, BASE, FILES
from verify_choice_cpu import Cpu

class NameCpu(Cpu):

    def __init__(self, evidence, saved_value):
        super().__init__(evidence)
        self.saved_value = saved_value
        self.parameter_reads = []

    def call(self, method, args, new=False):
        if method['owner'] == 'inputPanelSet' and method['name'] == 'get_Engine':
            return 'engine-stub'
        if method['name'] == 'GetParameter':
            assert args[1] == 'PlayerSystemName'
            self.parameter_reads.append(args[1])
            return self.saved_value
        return super().call(method, args, new)

def main(stage=STAGE, evidence_path=None, output_path=None):
    evidence = load(evidence_path or REGRESSION / 'actual-default-name-il.v10.json')
    before, after = (evidence['before'][0], evidence['after'][0])
    helper = evidence['helpers'][0]
    cases = [None, '', 'レハト', '雷哈特', 'レハト改', '张三', '林小月', 'AAAAA', '自定义姓名', '瓦伊尔', 'ヴァイル', '  레하트']
    outcomes = []
    for saved in cases:
        outputs = {}
        for label, method in [('broken', before), ('repaired', after)]:
            cpu = NameCpu(evidence, saved)
            panel = {}
            stop = next((index + 1 for index, ins in enumerate(method['instructions']) if ins['op'] == 'stfld' and ins['value'].endswith('::allnameText')))
            cpu.run(method, [panel], stop=stop)
            assert cpu.parameter_reads == ['PlayerSystemName']
            assert panel['num'] == 0 and panel['nameText'] == [None] * 5
            outputs[label] = panel['allnameText']
        expected = '雷哈特' if saved == 'レハト' else saved
        assert outputs['broken'] == saved and outputs['repaired'] == expected
        assert NameCpu(evidence, saved).run(helper, [saved]) == expected
        outcomes.append({'saved_name': saved, **outputs, 'custom_name_preserved': saved == 'レハト' or outputs['repaired'] == saved})
    unchanged = {filename: sha(stage / filename) == sha(BASE / filename) for filename in FILES if filename != 'Managed/Assembly-CSharp.dll'}
    assert all(unchanged.values())
    report = {'all_checks_passed': True, 'runtime_tested': False, 'target_code_executed': False, 'cases': outcomes, 'actual_saved_assembly_sha256': sha(stage / 'Managed/Assembly-CSharp.dll'), 'only_changed_existing_method': evidence['changed_existing_methods'], 'other_v2_methods_unchanged': evidence['unchanged_v2_methods'], 'resources_and_utage_unchanged': unchanged, 'menu_behavior': 'Original script and every menu/input exit method preserved; no early menu restore', 'original_menu_evidence': {'hide_sheet': 'Op', 'hide_row': 122, 'restore_row': 480, 'screenshot_dialogue_row': 176}, 'saved_data_writes': False, 'scope': 'Actual OnEnable IL through PlayerSystemName read, exact-default conversion and allnameText assignment; original character splitting/rendering/confirmation methods unchanged, Unity access stubbed'}
    write(output_path or REGRESSION / 'default-name-cpu-verification.v10.json', report)
    print(json.dumps({key: value for key, value in report.items() if key != 'cases'}, ensure_ascii=False, indent=2), flush=True)
    return report
if __name__ == '__main__':
    main()
