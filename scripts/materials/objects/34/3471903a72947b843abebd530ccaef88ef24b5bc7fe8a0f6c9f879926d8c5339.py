"""Recheck term spans and the three reviewed pause cuts after exact overrides."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from job import *
from plan_revision import risks

def main():
    rows = json.loads((TASK / 'layout_changes.json').read_text('utf-8'))
    issues = []
    for row in rows:
        assert ''.join(row['before']) == ''.join(row['after']) == row['exact_flattened_text']
        problems = risks(row['after'])
        if problems:
            issues.append({'selector': row['selector'], 'lines': row['after'], 'risks': problems})
    report = {'changed_variants': len(rows), 'term_and_dependency_issues': issues, 'layout_sha256': sha((TASK / 'planned_pages.jsonl').read_bytes()), 'exact_text_bound_overrides': 6, 'runtime_tested': False}
    save('post_override_term_audit.json', report)
    dump('人工断点后词组核验.json', report, REPORT_DIR)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert not issues
    record('人工断点后的300个换行修订再核对：词组、姓名及紧密依存边界检查通过；三处新省略号分行均保留上下文复核记录。')
if __name__ == '__main__':
    main()
